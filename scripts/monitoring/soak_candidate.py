#!/usr/bin/env python3
"""soak_candidate.py (python3.6, runs on master) - light 2h candidate soak sampler.

Every INTERVAL seconds:
  - GET  candidate /health                     -> expect 200
  - POST candidate /v1/chat/completions (stream, 16 tok, temp 0) -> expect 200 and content
  - GET  candidate /metrics -> kv usage, requests running/waiting, spec acceptance stats (if present)
  - append one JSON line to --out ; every sample prints "ts ok health chat kv running mem"
- Also appends a final summary object to --out-summary on exit (SIGTERM or duration reached).

No secrets: uses no auth header (candidate raw port) or optional --api-key (never written).
"""
import argparse, json, os, re, statistics, sys, time, urllib.request, signal

DONE = {"stop": False}


def _sig(_s, _f):
    DONE["stop"] = True


def http(url, data=None, timeout=60, key=None):
    hdr = {"Content-Type": "application/json"} if data else {}
    if key:
        hdr["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=data, headers=hdr)
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return r.status, raw, time.time() - t0


def metrics(base, key=None):
    try:
        st, raw, _ = http(base + "/metrics", timeout=20, key=key)
    except Exception:
        return {}
    txt = raw.decode("utf-8", "replace")
    out = {}
    for line in txt.splitlines():
        if line.startswith("#"):
            continue
        for k in ("vllm:kv_cache_usage_perc", "vllm:num_requests_running",
                  "vllm:num_requests_waiting", "vllm:generation_tokens_total",
                  "vllm:spec_decode_num_accepted_tokens_total",
                  "vllm:spec_decode_num_draft_tokens_total",
                  "vllm:spec_decode_num_accepted_tokens_per_pos_total",
                  "vllm:prefix_cache_hits_total", "vllm:prefix_cache_queries_total"):
            if line.startswith(k):
                m = re.search(r"\s([0-9eE.+\-]+)$", line)
                if m:
                    try:
                        out[k.split(":")[1]] = float(m.group(1))
                    except ValueError:
                        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="http://node13:8011")
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration-h", type=float, default=2.0)
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--api-key", default="")
    args = ap.parse_args()
    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    end = time.time() + args.duration_h * 3600
    key = args.api_key or None
    body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": "Reply with OK"}],
                       "max_tokens": 16, "temperature": 0, "stream": True,
                       "reasoning_effort": "none"}).encode()
    rows = []
    while not DONE["stop"] and time.time() < end:
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        rec = {"ts": ts, "epoch": time.time()}
        try:
            st, _, _ = http(args.base + "/health", timeout=15, key=key)
            rec["health"] = st
        except Exception as e:
            rec["health"] = str(e)[:80]
        t0 = time.time()
        try:
            st, raw, _ = http(args.base + "/v1/chat/completions", data=body, timeout=90, key=key)
            rec["chat"] = st
            rec["chat_t"] = round(time.time() - t0, 2)
            rec["chat_has_ok"] = (b"OK" in raw)
        except Exception as e:
            rec["chat"] = str(e)[:80]
        rec["m"] = metrics(args.base, key=key)
        rows.append(rec)
        try:
            with open(args.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
        except Exception:
            pass
        print(json.dumps({"ts": ts, "health": rec.get("health"), "chat": rec.get("chat"),
                          "kv": rec.get("m", {}).get("kv_cache_usage_perc"),
                          "run": rec.get("m", {}).get("num_requests_running"),
                          "acc": rec.get("m", {}).get("spec_decode_num_accepted_tokens_total"),
                          "draft": rec.get("m", {}).get("spec_decode_num_draft_tokens_total")}), flush=True)
        next_at = time.time() + args.interval
        while time.time() < min(end, next_at) and not DONE["stop"]:
            time.sleep(1)
    # summary
    n = len(rows)
    def bad(field):
        return sum(1 for r in rows if r.get(field) != 200)
    kv = [r.get("m", {}).get("kv_cache_usage_perc") for r in rows if isinstance(r.get("m", {}).get("kv_cache_usage_perc"), float)]
    summary = {"base": args.base, "samples": n, "duration_h_target": args.duration_h,
               "first_ts": rows[0]["ts"] if rows else None, "last_ts": rows[-1]["ts"] if rows else None,
               "health_bad": bad("health"), "chat_bad": bad("chat"),
               "chat_ok_content": sum(1 for r in rows if r.get("chat_has_ok")),
               "chat_t_max": max([r.get("chat_t", 0) for r in rows]) if rows else None,
               "kv_max": max(kv) if kv else None}
    with open(args.out.replace(".jsonl", "_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("SOAK_SUMMARY", json.dumps(summary))


if __name__ == "__main__":
    main()
