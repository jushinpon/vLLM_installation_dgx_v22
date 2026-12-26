#!/usr/bin/env python3
"""S15 ten-student stress test (python3.6, master).

Runs through the candidate path http://127.0.0.1:8008 (nginx -> admission gate -> Bifrost -> vLLM)
with 10 synthetic student tokens (s15c1..10, created before, removed after).

Phase 1 "normal": each student-agent executes a mixed workload sequentially:
    2 chat (96 tok), 1 coding (256), 1 reasoning (thinking high, 300), 1 long-context (~50K tok prompt, 16),
    1 tool-call (128), 1 streaming cancellation (~1.5 s then close)
Phase 2 "burst20": 20 simultaneous requests (2 per student)
Phase 3 "burst40": 40 simultaneous requests (4 per student)
Phase 4 "recovery": 1 request per student after the bursts
Measurements: success rate, per-student tok/s, TTFT p50/p95, queue (gate waited) max/p95,
admission state polling (max queued), cancellations, OOM/restart checks (done by wrapper).
Raw: /root/s15_results.jsonl, summary /root/s15_summary.json
"""
import concurrent.futures
import http.client
import json
import os
import socket
import statistics
import sys
import threading
import time

CAND = ("127.0.0.1", 8008)
GATE_STATE = "http://127.0.0.1:8009/_admission/state"
GATE_LOG = "/local_opt/lab-vllm-gateway/admission_gate.log"
RES = "/root/s15_results.jsonl"
PREFIX = "s15c"
MAX_TOKENS_LOG = 0.0
_LOCK = threading.Lock()


def students():
    d = json.load(open("/local_opt/lab-vllm-gateway/config/students_tokens.json"))
    return {k: v["token"] for k, v in d["students"].items()
            if isinstance(v, dict) and v.get("enabled") and v.get("token") and k.startswith(PREFIX)}


def pct(vals, p):
    if not vals:
        return None
    vs = sorted(vals)
    k = (len(vs) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(vs) - 1)
    return vs[f] if f == c else vs[f] + (vs[c] - vs[f]) * (k - f)


def req(host, tok, body, stream=False, timeout=400, abort_after=None):
    """POST /v1/chat/completions. Returns metrics dict."""
    body = dict(body)
    body.setdefault("model", "mel_llm")
    body.setdefault("temperature", 0)
    body.setdefault("stream", stream)
    data = json.dumps(body).encode()
    t0 = time.time()
    conn = http.client.HTTPConnection(host[0], host[1], timeout=timeout)
    try:
        conn.request("POST", "/v1/chat/completions", body=data, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + tok})
        r = conn.getresponse()
    except Exception as e:
        return {"ok": False, "status": 0, "err": type(e).__name__ + ":" + str(e)[:120], "total": time.time() - t0}
    if r.status != 200:
        b = r.read()[:200].decode("utf-8", "replace")
        conn.close()
        return {"ok": False, "status": r.status, "err": b[:160], "total": time.time() - t0}
    first_t, chunks, usage = None, 0, None
    if stream:
        while True:
            line = r.readline()
            if not line:
                break
            s = line.decode("utf-8", "replace").strip()
            if not s.startswith("data:"):
                continue
            p = s[5:].strip()
            if p == "[DONE]":
                break
            try:
                d = json.loads(p)
            except Exception:
                continue
            if d.get("usage"):
                usage = d["usage"]
            ch = d.get("choices") or []
            if ch:
                delta = ch[0].get("delta") or {}
                if delta.get("content") or delta.get("reasoning"):
                    if first_t is None:
                        first_t = time.time()
                    chunks += 1
            if abort_after is not None and first_t is not None and (time.time() - first_t) >= abort_after:
                conn.close()  # simulate client cancellation
                return {"ok": True, "status": 200, "cancelled": True, "ttft": first_t - t0,
                        "chunks_before_cancel": chunks, "total": time.time() - t0}
    else:
        raw = r.read()
        try:
            d = json.loads(raw)
            usage = d.get("usage")
            ch = d.get("choices") or []
            txt = (ch[0].get("message") or {}).get("content") if ch else None
            first_t = time.time()
            chunks = usage.get("completion_tokens", 1) if usage else 1
            finish = ch[0].get("finish_reason") if ch else None
            tc = (ch[0].get("message") or {}).get("tool_calls") if ch else None
            conn.close()
            return {"ok": True, "status": 200, "ttft": first_t - t0, "total": time.time() - t0,
                    "completion_tokens": (usage or {}).get("completion_tokens"),
                    "prompt_tokens": (usage or {}).get("prompt_tokens"),
                    "finish": finish, "tool_calls": bool(tc),
                    "text": (txt or "")[:80]}
        except Exception as e:
            conn.close()
            return {"ok": False, "status": 200, "err": "parse:" + str(e)[:80], "total": time.time() - t0}
    conn.close()
    return {"ok": True, "status": 200, "ttft": (first_t - t0) if first_t else None,
            "total": time.time() - t0, "completion_tokens": (usage or {}).get("completion_tokens"),
            "prompt_tokens": (usage or {}).get("prompt_tokens"), "chunks": chunks}


def log_rec(rec):
    with _LOCK:
        with open(RES, "a") as f:
            f.write(json.dumps(rec) + "\n")


def sampler(stop, samples):
    import urllib.request
    while not stop.is_set():
        try:
            with urllib.request.urlopen(GATE_STATE, timeout=3) as r:
                d = json.loads(r.read().decode())
            samples.append({"t": time.time(), "running": d.get("running"), "queued": d.get("queued"),
                            "tokens": d.get("tokens_reserved")})
        except Exception:
            pass
        stop.wait(0.5)


def workload_student(sid, tok):
    """Phase 1 scripted mixed workload for one student."""
    recs = []
    t0 = time.time()
    cases = [
        ("chat", {"messages": [{"role": "user", "content": "Reply exactly with: OK"}], "max_tokens": 96, "reasoning_effort": "none"}),
        ("chat", {"messages": [{"role": "user", "content": "Name one good practice for backing up lab servers."}], "max_tokens": 96, "reasoning_effort": "none"}),
        ("coding", {"messages": [{"role": "user", "content": "Write a Python function that parses a CSV line and returns a dict."}], "max_tokens": 256, "reasoning_effort": "none"}),
        ("reasoning", {"messages": [{"role": "user", "content": "Compute the determinant of the 2x2 matrix [[3,1],[2,4]] and explain."}], "max_tokens": 300, "reasoning_effort": "high"}),
        ("long", {"messages": [{"role": "user", "content": ("The quick brown fox jumps over the lazy dog. " * 3400) + "\n\nWhat is the first sentence?"}], "max_tokens": 16, "reasoning_effort": "none"}),
        ("tools", {"messages": [{"role": "user", "content": "What is the weather in Taipei? Use the tool."}], "max_tokens": 128, "reasoning_effort": "none",
                   "tools": [{"type": "function", "function": {"name": "get_weather", "description": "Get weather", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]}),
        ("stream_ok", {"messages": [{"role": "user", "content": "Count from 1 to 10."}], "max_tokens": 64, "reasoning_effort": "none"}),
    ]
    for kind, body in cases:
        r = req(CAND, tok, body, stream=(kind == "stream_ok"), timeout=400)
        r.update({"phase": "normal", "student": sid, "kind": kind})
        recs.append(r)
        log_rec(r)
    # cancellation test
    r = req(CAND, tok, {"messages": [{"role": "user", "content": "Write a 2000-word essay on thermodynamics."}],
                        "max_tokens": 2000, "reasoning_effort": "none"}, stream=True, abort_after=1.5)
    r.update({"phase": "normal", "student": sid, "kind": "cancel"})
    recs.append(r)
    log_rec(r)
    elapsed = time.time() - t0
    ok_recs = [x for x in recs if x.get("ok")]
    comp = sum((x.get("completion_tokens") or 0) for x in ok_recs if not x.get("cancelled"))
    return {"student": sid, "elapsed": elapsed, "requests": len(recs),
            "ok": len(ok_recs), "cancelled": sum(1 for x in recs if x.get("cancelled")),
            "completion_tokens": comp, "tok_per_s": comp / elapsed if elapsed else None}


def burst(phase, per_student, toks):
    t0 = time.time()
    jobs = []
    bodies = [
        {"messages": [{"role": "user", "content": "Say one short sentence about the ocean."}], "max_tokens": 64, "reasoning_effort": "none"},
        {"messages": [{"role": "user", "content": "Say one short sentence about the sky."}], "max_tokens": 64, "reasoning_effort": "none"},
        {"messages": [{"role": "user", "content": "Say one short sentence about mountains."}], "max_tokens": 64, "reasoning_effort": "none"},
        {"messages": [{"role": "user", "content": "Say one short sentence about the sun."}], "max_tokens": 64, "reasoning_effort": "none"},
    ]

    def one(sid):
        out = []
        for j in range(per_student):
            r = req(CAND, toks[sid], bodies[j % len(bodies)], stream=False, timeout=400)
            r.update({"phase": phase, "student": sid, "seq": j})
            log_rec(r)
            out.append(r)
        return out

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(toks) * per_student) as ex:
        futs = [ex.submit(one, sid) for sid in sorted(toks)]
        for f in futs:
            results.extend(f.result())
    elapsed = time.time() - t0
    ok = [r for r in results if r.get("ok")]
    codes = {}
    for r in results:
        c = str(r.get("status"))
        codes[c] = codes.get(c, 0) + 1
    return {"phase": phase, "requests": len(results), "elapsed": elapsed,
            "ok": len(ok), "status_counts": codes,
            "ok_rate": len(ok) / max(len(results), 1),
            "ttft_p50": pct([r["ttft"] for r in ok if r.get("ttft")], 50),
            "ttft_p95": pct([r["ttft"] for r in ok if r.get("ttft")], 95),
            "completion_tokens": sum((r.get("completion_tokens") or 0) for r in ok),
            "aggregate_tok_s": sum((r.get("completion_tokens") or 0) for r in ok) / elapsed if elapsed else None}


def main():
    toks = students()
    if len(toks) != 10:
        print("need 10 synthetic students %s*, found %d" % (PREFIX, len(toks)))
        sys.exit(2)
    # clear gate log marker position
    try:
        log_size0 = os.path.getsize(GATE_LOG)
    except OSError:
        log_size0 = 0
    stop = threading.Event()
    samples = []
    th = threading.Thread(target=sampler, args=(stop, samples), daemon=True)
    th.start()

    # ---- Phase 1 normal workload
    t0 = time.time()
    per_student = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(workload_student, sid, toks[sid]) for sid in sorted(toks)]
        for f in futs:
            per_student.append(f.result())
    phase1_elapsed = time.time() - t0

    # ---- Phase 2 & 3 bursts
    burst20 = burst("burst20", 2, toks)
    time.sleep(5)
    burst40 = burst("burst40", 4, toks)
    time.sleep(5)
    # ---- Phase 4 recovery: one request per student after bursts
    rec_ok = 0
    rec_codes = {}
    for sid in sorted(toks):
        r = req(CAND, toks[sid], {"messages": [{"role": "user", "content": "Reply OK"}], "max_tokens": 16, "reasoning_effort": "none"})
        r.update({"phase": "recovery", "student": sid})
        log_rec(r)
        c = str(r.get("status"))
        rec_codes[c] = rec_codes.get(c, 0) + 1
        if r.get("ok"):
            rec_ok += 1

    stop.set()
    th.join(timeout=2)

    # gate log waits since start
    waits = []
    disconnects = 0
    try:
        with open(GATE_LOG, "r", errors="replace") as f:
            f.seek(log_size0)
            for line in f:
                if "waited=" in line:
                    try:
                        waits.append(float(line.split("waited=")[1].split("s")[0]))
                    except Exception:
                        pass
                if "client_disconnect" in line:
                    disconnects += 1
    except Exception:
        pass

    normal = [p for p in per_student]
    tot_req = sum(p["requests"] for p in normal)
    tot_ok = sum(p["ok"] for p in normal)
    summary = {
        "phase1": {
            "students": len(per_student), "elapsed_s": phase1_elapsed,
            "requests": tot_req, "ok": tot_ok, "success_rate": tot_ok / max(tot_req, 1),
            "cancelled": sum(p["cancelled"] for p in per_student),
            "per_student_tok_s_min": min([p["tok_per_s"] for p in per_student if p["tok_per_s"]] or [0]),
            "per_student_tok_s_mean": statistics.mean([p["tok_per_s"] for p in per_student if p["tok_per_s"]] or [0]),
            "completion_tokens": sum(p["completion_tokens"] for p in per_student),
            "students_completed": sum(1 for p in per_student if p["requests"] == p["ok"] and p["cancelled"] >= 1),
            "per_student": per_student,
        },
        "burst20": burst20,
        "burst40": burst40,
        "recovery": {"requests": len(toks), "ok": rec_ok, "status_counts": rec_codes},
        "gate": {
            "max_queued_seen": max([s["queued"] or 0 for s in samples] or [0]),
            "max_running_seen": max([s["running"] or 0 for s in samples] or [0]),
            "queue_waits_count": len(waits),
            "queue_wait_max_s": max(waits) if waits else 0,
            "queue_wait_p95_s": pct(waits, 95) if waits else 0,
            "client_disconnects_logged": disconnects,
        },
    }
    open("/root/s15_summary.json", "w").write(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "phase1"}, indent=1))
    print("PHASE1", json.dumps({k: v for k, v in summary["phase1"].items() if k != "per_student"}, indent=1))
    print("PER_STUDENT", json.dumps([{k: (round(v, 2) if isinstance(v, float) else v) for k, v in p.items()} for p in normal]))


if __name__ == "__main__":
    main()
