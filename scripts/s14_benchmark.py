#!/usr/bin/env python3
"""S14 benchmark harness (python3.6, runs on master).

Measures per request through the public gateway (:9000):
  TTFT, ITL, total latency, output tok/s, prompt tok/s, success
Phases:
  single       c=1, N requests, thinking off
  conc_2/4/10  concurrency sweep (N per client)
  long         1 request with 150K-token prompt
  gw_overhead  direct node13:8000 vs gateway :9000 (same request)
Samples node13 free -m + nvidia-smi memory and /metrics kv usage during phases.
Results appended to /root/s14_results.jsonl (raw) and printed as a summary.
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import threading
import time
import http.client

GATEWAY = ("127.0.0.1", 9000)
DIRECT = ("node13", 8000)
PROMPT = ("You are evaluating a small scientific computing library. "
          "Explain in a single concise paragraph how to compute the eigenvalues "
          "of a 4x4 symmetric matrix numerically.")
OUT = "/root/s14_results.jsonl"
RES_LOCK = threading.Lock()


def tokens():
    d = json.load(open("/local_opt/lab-vllm-gateway/config/students_tokens.json"))
    out = {}
    for k, v in d.get("students", {}).items():
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            out[k] = v["token"]
    return out


TOK = None
BENCH_PREFIX = "s14c"
TOKENS = {}


def token():
    t = tokens()
    bench = [v for k, v in sorted(t.items()) if k.startswith(BENCH_PREFIX)]
    if bench:
        return bench[0]
    for k, v in sorted(t.items()):
        return v
    raise SystemExit("no token")


def chat_stream(host, port, messages, max_tokens=128, thinking=False, timeout=300, tok=None):
    """One streaming request. Returns dict of metrics."""
    body = {
        "model": "mel_llm",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if not thinking:
        body["reasoning_effort"] = "none"
    data = json.dumps(body).encode()
    t0 = time.time()
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    conn.request("POST", "/v1/chat/completions", body=data, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + (tok or TOK),
    })
    r = conn.getresponse()
    if r.status != 200:
        err = r.read()[:200]
        conn.close()
        return {"ok": False, "status": r.status, "error": err.decode("utf-8", "replace"),
                "total": time.time() - t0}
    first_t = None
    token_times = []
    usage = None
    n_chunks = 0
    while True:
        line = r.readline()
        if not line:
            break
        s = line.decode("utf-8", "replace").strip()
        if not s.startswith("data:"):
            continue
        payload = s[5:].strip()
        if payload == "[DONE]":
            break
        try:
            d = json.loads(payload)
        except Exception:
            continue
        if d.get("usage"):
            usage = d["usage"]
        ch = d.get("choices") or []
        if ch:
            delta = ch[0].get("delta") or {}
            if delta.get("content") or delta.get("reasoning") or delta.get("reasoning_content"):
                now = time.time()
                if first_t is None:
                    first_t = now
                token_times.append(now)
                n_chunks += 1
    t_end = time.time()
    conn.close()
    total = t_end - t0
    ttft = (first_t - t0) if first_t else None
    completion = (usage or {}).get("completion_tokens") or max(n_chunks, 0)
    prompt_tokens = (usage or {}).get("prompt_tokens")
    itl = None
    if len(token_times) > 2:
        itl = (token_times[-1] - token_times[0]) / (len(token_times) - 1)
    return {
        "ok": True, "status": 200,
        "ttft": ttft, "total": total, "completion_tokens": completion,
        "prompt_tokens": prompt_tokens,
        "itl": itl,
        "out_tok_s": (completion / total) if total > 0 else None,
        "prompt_tok_s": (prompt_tokens / ttft) if (prompt_tokens and ttft and ttft > 0) else None,
        "n_chunks": n_chunks,
    }


def save(rec):
    with RES_LOCK:
        with open(OUT, "a") as f:
            f.write(json.dumps(rec) + "\n")


def pct(values, p):
    if not values:
        return None
    vs = sorted(values)
    k = (len(vs) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(vs) - 1)
    if f == c:
        return vs[f]
    return vs[f] + (vs[c] - vs[f]) * (k - f)


class Sampler(threading.Thread):
    def __init__(self, label, interval=2.0):
        threading.Thread.__init__(self, daemon=True)
        self.label = label
        self.interval = interval
        self.stop = threading.Event()
        self.samples = []

    def run(self):
        while not self.stop.is_set():
            try:
                out = subprocess.run(
                    ["ssh", "node13",
                     "free -m | sed -n 2p; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader; "
                     "curl -s -m 3 http://127.0.0.1:8000/metrics | grep -E '^vllm:(gpu_cache_usage_perc|num_requests_running|num_requests_waiting)' | head -6"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10).stdout.decode()
                self.samples.append((time.time(), out.strip()))
            except Exception:
                pass
            self.stop.wait(self.interval)

    def summary(self):
        mems = []
        kv = []
        for _, o in self.samples:
            parts = [x for x in o.splitlines() if x.strip()]
            for p in parts:
                toks = p.split()
                if p.startswith("Mem:"):
                    try:
                        mems.append(int(toks[-1]))  # available MiB
                    except Exception:
                        pass
                elif p.startswith("vllm:gpu_cache_usage_perc") or p.startswith("vllm:kv_cache"):
                    try:
                        kv.append(float(toks[-1]))
                    except Exception:
                        pass
        return {
            "samples": len(self.samples),
            "mem_available_MiB_min": min(mems) if mems else None,
            "mem_available_MiB_max": max(mems) if mems else None,
            "kv_cache_usage_max": max(kv) if kv else None,
        }


def run_phase(label, concurrency, per_client, max_tokens=128, thinking=False):
    print("== phase", label, "concurrency", concurrency, "per_client", per_client, flush=True)
    sampler = Sampler(label)
    sampler.start()
    results = []
    t_phase0 = time.time()

    bench_toks = [v for k, v in sorted(TOKENS.items()) if k.startswith(BENCH_PREFIX)] or [TOK]

    def worker(i):
        out = []
        tok = bench_toks[i % len(bench_toks)]
        for j in range(per_client):
            msgs = [{"role": "system", "content": "You are a helpful engineering assistant."},
                    {"role": "user", "content": PROMPT + " (variant %d)" % j}]
            r = chat_stream(GATEWAY[0], GATEWAY[1], msgs, max_tokens=max_tokens, thinking=thinking, tok=tok)
            r.update({"phase": label, "client": i, "seq": j, "concurrency": concurrency})
            out.append(r)
            save(r)
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
        futs = [ex.submit(worker, i) for i in range(concurrency)]
        for f in futs:
            results.extend(f.result())
    phase_time = time.time() - t_phase0
    sampler.stop.set()
    sampler.join(timeout=3)
    ok = [r for r in results if r.get("ok")]
    ttfts = [r["ttft"] for r in ok if r.get("ttft")]
    totals = [r["total"] for r in ok]
    itls = [r["itl"] for r in ok if r.get("itl")]
    outts = [r["out_tok_s"] for r in ok]
    comp = sum(r["completion_tokens"] for r in ok)
    summ = {
        "phase": label, "concurrency": concurrency, "requests": len(results),
        "success": len(ok), "success_rate": len(ok) / max(len(results), 1),
        "phase_time_s": phase_time,
        "aggregate_out_tok_s": (comp / phase_time) if phase_time > 0 else None,
        "per_user_out_tok_s_mean": (sum(outts) / len(outts)) if outts else None,
        "ttft_p50": pct(ttfts, 50), "ttft_p95": pct(ttfts, 95), "ttft_p99": pct(ttfts, 99),
        "itch_p50": pct(itls, 50), "itl_p95": pct(itls, 95), "itl_p99": pct(itls, 99),
        "total_p50": pct(totals, 50), "total_p95": pct(totals, 95), "total_p99": pct(totals, 99),
        "completion_tokens": comp,
        "prompt_tok_s_p50": pct([r["prompt_tok_s"] for r in ok if r.get("prompt_tok_s")], 50),
        "resource": sampler.summary(),
    }
    save({"summary": summ})
    print(json.dumps(summ, indent=1), flush=True)
    return summ


def gateway_overhead():
    print("== phase gw_overhead", flush=True)
    res = []
    for label, (h, p) in (("gateway", GATEWAY), ("direct", DIRECT)):
        for _ in range(3):
            r = chat_stream(h, p, [{"role": "user", "content": "Reply with OK"}], max_tokens=8, thinking=False)
            r.update({"phase": "gw_overhead", "path": label})
            res.append(r)
            save(r)
    g = [r for r in res if r["path"] == "gateway" and r["ok"]]
    d = [r for r in res if r["path"] == "direct" and r["ok"]]
    out = {"phase": "gw_overhead",
           "gateway_ttft_p50": pct([x["ttft"] for x in g if x["ttft"]], 50),
           "direct_ttft_p50": pct([x["ttft"] for x in d if x["ttft"]], 50),
           "gateway_total_p50": pct([x["total"] for x in g], 50),
           "direct_total_p50": pct([x["total"] for x in d], 50)}
    save({"summary": out})
    print(json.dumps(out, indent=1), flush=True)


def long_context():
    print("== phase long_context", flush=True)
    # build a 150K-token prompt once
    text = "The quick brown fox jumps over the lazy dog. " * 11000
    msgs = [{"role": "user", "content": text + "\n\nWhat is the first sentence of this text?"}]
    r = chat_stream(GATEWAY[0], GATEWAY[1], msgs, max_tokens=12, thinking=False, timeout=600)
    r.update({"phase": "long_context"})
    save(r)
    out = {k: r.get(k) for k in ("ok", "status", "ttft", "total", "prompt_tokens",
                                  "prompt_tok_s", "completion_tokens")}
    save({"summary": {"phase": "long_context", **out}})
    print(json.dumps(out, indent=1), flush=True)


def main():
    global TOK, TOKENS
    TOKENS = tokens()
    TOK = token()
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "phases"):
        run_phase("single_think_off", 1, 5)
        run_phase("single_think_on", 1, 3, thinking=True)
        for c in (2, 4, 10):
            run_phase("conc_%d" % c, c, 2)
        gateway_overhead()
    if which in ("all", "long"):
        long_context()
    print("done", flush=True)


if __name__ == "__main__":
    main()
