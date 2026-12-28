#!/usr/bin/env python3
"""long_context_ladder_test.py - T4: long-context prefill ladder through the gateway.

Run on the master (python3.6):
    python3 scripts/benchmark/long_context_ladder_test.py            # 50K,100K,200K,300K
    python3 scripts/benchmark/long_context_ladder_test.py 50000 100000

For each prompt size it measures, through nginx :9000 -> normalizer -> vLLM:
  * HTTP status (200 expected; a 504 means prefill exceeded proxy_read_timeout=900s)
  * time to first streamed token (TTFT) and total wall time
  * exact usage.prompt_tokens reported by vLLM
Then it fires 4 concurrent ~100K prompts to confirm no OOM/500.
No prompt text or token is logged.
"""
import concurrent.futures as cf
import json
import sys
import time
import urllib.error
import urllib.request

GW = "http://127.0.0.1:9000"
TOKENS_FILE = "/local_opt/lab-vllm-gateway/config/students_tokens.json"
BASE_SENTENCE = "The quick brown fox jumps over the lazy dog. "


def load_token():
    with open(TOKENS_FILE) as fh:
        d = json.load(fh)
    for v in reversed(list(d["students"].values())):
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            return v["token"]
    raise SystemExit("no enabled student token")


def tokenize(text):
    """Count tokens via vLLM /tokenize on node13 directly (no auth there)."""
    req = urllib.request.Request("http://node13:8000/tokenize",
                                 data=json.dumps({"model": "mel_llm", "prompt": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=120)
        return r.json().get("count")
    except Exception:
        return None


def make_prompt(target_tokens, ratio, cache):
    if ratio is None:
        n = int(target_tokens / 12)
        return BASE_SENTENCE * max(1, n)
    n = int(target_tokens / ratio)
    return BASE_SENTENCE * max(1, n)


def run_prompt(tok, prompt, label):
    body = json.dumps({
        "model": "mel_llm",
        "messages": [{"role": "user", "content": prompt + "\nReply with the single word DONE."}],
        "max_tokens": 8, "temperature": 0, "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode()
    req = urllib.request.Request(GW + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok})
    t0 = time.time()
    ttft = None
    prompt_tokens = None
    content = ""
    try:
        r = urllib.request.urlopen(req, timeout=1200)
        status = r.status
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            try:
                d = json.loads(line[5:].strip())
            except Exception:
                continue
            if d.get("usage"):
                prompt_tokens = d["usage"].get("prompt_tokens")
            ch = (d.get("choices") or [{}])[0]
            if ch.get("delta", {}).get("content"):
                if ttft is None:
                    ttft = time.time() - t0
                content += ch["delta"]["content"]
    except urllib.error.HTTPError as e:
        status = e.code
        content = e.read()[:200].decode("utf-8", "replace")
    except Exception as e:
        status = 599
        content = repr(e)
    total = time.time() - t0
    print("%-8s status=%s prompt_tokens=%s ttft=%s total=%.1fs content=%r" % (
        label, status, prompt_tokens, ("%.1fs" % ttft) if ttft else None, total, content[:30]), flush=True)
    return status, prompt_tokens, ttft, total


def main():
    levels = [int(x) for x in sys.argv[1:]] or [50000, 100000, 200000, 300000]
    tok = load_token()
    # calibrate tokens per sentence once
    sample = BASE_SENTENCE * 50
    c = tokenize(sample)
    ratio = (c / 50.0) if c else None
    print("calibration: sentence_tokens=%s" % ratio, flush=True)

    results = []
    for target in levels:
        prompt = make_prompt(target, ratio, None)
        st, pt, ttft, total = run_prompt(tok, prompt, label="%dK" % (target // 1000))
        results.append((target, st, pt, ttft, total))
        if st != 200:
            print("stopping ladder: non-200 at %d" % target, flush=True)
            break

    # 4 concurrent ~100K prompts (skip if ladder broke at/below 100K)
    if results and results[-1][1] == 200 and results[-1][0] >= 100000:
        prompt = make_prompt(100000, ratio, None)
        print("start 4 concurrent ~100K prompts", flush=True)
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(run_prompt, tok, prompt, "c100K-%d" % i) for i in range(4)]
            cres = [f.result() for f in futs]
        ok = all(r[0] == 200 for r in cres)
        print("concurrent_100K_4: %s" % ("PASS" if ok else "FAIL"), flush=True)
    print("LADDER DONE", flush=True)


if __name__ == "__main__":
    main()
