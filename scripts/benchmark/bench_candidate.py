#!/usr/bin/env python3
"""bench_candidate.py (python3.6, runs on master) - concurrency benchmark for any OpenAI-compat endpoint.

Usage (on master):
  python3 bench_candidate.py --host node13 --port 8011 --label A2 --out /root/s2/A2_bench.jsonl
  (add --api-key-env VAR or --token-file for auth; raw vLLM candidate needs none)

Phases: single(c=1 x5), conc4 (4x2), conc10 (10x2), long (110K prompt, 12 tok).
Each record: ok,status,ttft,total,completion_tokens,prompt_tokens,output_tok_s,prompt_tok_s,itl.
"""
import argparse, concurrent.futures, json, os, statistics, sys, threading, time, http.client

PROMPT = ("You are evaluating a small scientific computing library. "
          "Explain in a single concise paragraph how to compute the eigenvalues "
          "of a 4x4 symmetric matrix numerically.")
LONG_TEXT = "The quick brown fox jumps over the lazy dog. " * 11000
LOCK = threading.Lock()


def chat_stream(host, port, messages, max_tokens=128, timeout=600, thinking=False, tok=None):
    body = {"model": "mel_llm", "messages": messages, "max_tokens": max_tokens,
            "temperature": 0, "stream": True, "stream_options": {"include_usage": True}}
    if not thinking:
        body["reasoning_effort"] = "none"
    data = json.dumps(body).encode()
    t0 = time.time()
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    hdr = {"Content-Type": "application/json"}
    if tok:
        hdr["Authorization"] = "Bearer " + tok
    conn.request("POST", "/v1/chat/completions", body=data, headers=hdr)
    r = conn.getresponse()
    if r.status != 200:
        err = r.read()[:200].decode("utf-8", "replace")
        conn.close()
        return {"ok": False, "status": r.status, "error": err, "total": time.time() - t0}
    first = None
    times = []
    usage = None
    nch = 0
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
            if delta.get("content") or delta.get("reasoning") or delta.get("reasoning_content"):
                now = time.time()
                if first is None:
                    first = now
                times.append(now)
                nch += 1
    t1 = time.time()
    conn.close()
    total = t1 - t0
    ttft = (first - t0) if first else None
    comp = (usage or {}).get("completion_tokens") or max(nch, 0)
    ptok = (usage or {}).get("prompt_tokens")
    gen = (t1 - first) if first else None
    itl = ((times[-1] - times[0]) / (len(times) - 1)) if len(times) > 2 else None
    return {"ok": True, "status": 200, "ttft": ttft, "total": total,
            "completion_tokens": comp, "prompt_tokens": ptok,
            "output_tok_s": (comp / gen) if (gen and gen > 0) else None,
            "prompt_tok_s": (ptok / (ttft or total)) if ptok else None,
            "itl": itl}


def phase(name, host, port, tok, clients, per_client, max_tokens, timeout=600):
    res = []
    t0 = time.time()
    def one(i):
        r = chat_stream(host, port, [{"role": "user", "content": PROMPT}],
                        max_tokens=max_tokens, timeout=timeout, tok=tok)
        r.update({"phase": name, "client": i})
        return r
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, clients)) as ex:
        for r in ex.map(one, [i % clients for i in range(clients * per_client)]):
            res.append(r)
    wall = time.time() - t0
    ok = [r for r in res if r.get("ok")]
    agg = sum(r.get("completion_tokens") or 0 for r in ok)
    summ = {"phase": name, "clients": clients, "requests": len(res), "ok": len(ok),
            "agg_tok_s": agg / wall if wall else None,
            "per_client_tok_s": (agg / wall / clients) if (wall and clients) else None,
            "ttft_p50": statistics.median([r["ttft"] for r in ok if r.get("ttft")]) if ok else None,
            "ttft_p95": (sorted([r["ttft"] for r in ok if r.get("ttft")])[int(0.95 * (len(ok) - 1))] if ok else None),
            "single_tok_s_median": statistics.median([r["output_tok_s"] for r in ok if r.get("output_tok_s")]) if ok else None,
            "failed": len(res) - len(ok), "wall_s": round(wall, 2)}
    return summ, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="node13")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--label", default="cand")
    ap.add_argument("--out", required=True)
    ap.add_argument("--token-file", default="")
    ap.add_argument("--long", action="store_true")
    args = ap.parse_args()
    tok = None
    if args.token_file:
        d = json.load(open(args.token_file))
        st = d.get("students", d)
        for k, v in st.items():
            if isinstance(v, dict) and v.get("enabled") and v.get("token"):
                tok = v["token"]; break
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    out = open(args.out, "a", encoding="utf-8")
    summaries = []
    def emit(s, rows):
        summaries.append(s)
        print(json.dumps(s), flush=True)
        with LOCK:
            for r in rows:
                out.write(json.dumps(r) + "\n")
            out.write(json.dumps({"summary": s}) + "\n")
    s, r = phase("single_c1", args.host, args.port, tok, 1, 5, 256); emit(s, r)
    s, r = phase("conc_4", args.host, args.port, tok, 4, 2, 256); emit(s, r)
    s, r = phase("conc_10", args.host, args.port, tok, 10, 2, 256); emit(s, r)
    if args.long:
        msgs = [{"role": "user", "content": LONG_TEXT + "\n\nWhat is the first sentence of this text?"}]
        rr = chat_stream(args.host, args.port, msgs, max_tokens=12, timeout=900, tok=tok)
        rr["phase"] = "long_context"
        s = {"phase": "long_context", "ok": 1 if rr.get("ok") else 0,
             "prompt_tokens": rr.get("prompt_tokens"), "ttft": rr.get("ttft"),
             "prompt_tok_s": ((rr.get("prompt_tokens") or 0) / rr["ttft"]) if rr.get("ttft") else None,
             "total": rr.get("total")}
        emit(s, [rr])
    out.close()
    with open(args.out.replace(".jsonl", "_summary.json"), "w", encoding="utf-8") as f:
        json.dump({"label": args.label, "host": args.host, "port": args.port, "summaries": summaries}, f, indent=2)
    print("WROTE", args.out)


if __name__ == "__main__":
    main()
