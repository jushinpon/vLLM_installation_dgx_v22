#!/usr/bin/env python3
"""concurrency_and_abort_test.py - T3 concurrency / quota / abort / reload checks.

Run on the master (python3.6).

  python3 scripts/benchmark/concurrency_and_abort_test.py [--gateway http://127.0.0.1:9000]

Checks (real requests; run in a low-traffic window):
  1. 10 concurrent short chats spread over up to 4 enabled student tokens
     (<=4 per token) -> all 200.
  2. Same-token concurrency cap: 8 concurrent long-ish requests on ONE token ->
     allowed ones 200 and the rest 429 with OpenAI-style JSON body (limit_conn 4).
  3. Aborted stream frees the slot: open a long stream, close after first chunk,
     wait, then /metrics must show no request running for that model and a new
     request must succeed.
  4. nginx -s reload while a stream is in flight: stream still completes.
"""
import argparse
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

GW = "http://127.0.0.1:9000"
TOKENS_FILE = "/local_opt/lab-vllm-gateway/config/students_tokens.json"


def load_tokens(n=4):
    with open(TOKENS_FILE) as fh:
        d = json.load(fh)
    out = []
    for name, v in d.get("students", {}).items():
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            out.append((name, v["token"]))
    if not out:
        raise SystemExit("no enabled tokens")
    return out[-n:]  # least-likely-busy tokens


def chat_body(max_tokens=16, stream=False):
    b = {"model": "mel_llm",
         "messages": [{"role": "user", "content": "Say OK."}],
         "max_tokens": max_tokens, "temperature": 0, "stream": stream,
         "chat_template_kwargs": {"enable_thinking": False}}
    return json.dumps(b).encode()


def call(gw, token, body, timeout=180, stream=False):
    req = urllib.request.Request(gw + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + token})
    t0 = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        if stream:
            data = r.read()
        else:
            data = r.read()
        return r.status, data, time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read(), time.time() - t0
    except Exception as e:
        return 599, str(e).encode(), time.time() - t0


def metrics_running(gw, token):
    req = urllib.request.Request(gw + "/metrics", headers={"Authorization": "Bearer " + token})
    try:
        txt = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")
    except Exception:
        return None
    for line in txt.splitlines():
        if line.startswith("vllm:num_requests_running"):
            try:
                return float(line.rsplit(" ", 1)[1])
            except Exception:
                pass
    return None


def check(name, ok, detail):
    print("[%s] %s -> %s" % ("PASS" if ok else "FAIL", name, detail))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default=GW)
    args = ap.parse_args()
    gw = args.gateway
    fails = 0
    toks = load_tokens(4)
    if len(toks) < 2:
        raise SystemExit("need at least 2 enabled tokens for the spread test")
    print("tokens available for test: %d (names hidden)" % len(toks))

    # ---- 1) 10 concurrent short chats spread across tokens ----
    res = [None] * 10

    def worker(i):
        name, tok = toks[i % len(toks)]
        res[i] = call(gw, tok, chat_body(16))

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    t0 = time.time()
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=120)
    wall = time.time() - t0
    codes = [r[0] if r else 0 for r in res]
    ok = all(c == 200 for c in codes)
    fails += check("10 concurrent short chats", ok, "codes=%s wall=%.1fs" % (codes, wall))

    # ---- 2) same-token concurrency cap ----
    name, tok = toks[0]
    res2 = [None] * 8

    def worker2(i):
        res2[i] = call(gw, tok, chat_body(600))

    ts = [threading.Thread(target=worker2, args=(i,)) for i in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=180)
    got200 = sum(1 for r in res2 if r and r[0] == 200)
    got429 = [r for r in res2 if r and r[0] == 429]
    body_ok = False
    if got429:
        try:
            d = json.loads(got429[0][1].decode("utf-8", "replace"))
            body_ok = isinstance(d.get("error"), dict) and bool(d["error"].get("message"))
        except Exception:
            pass
    fails += check("same-token concurrency cap", got200 >= 1 and len(got429) >= 1 and body_ok,
                   "200s=%d 429s=%d json429=%s" % (got200, len(got429), body_ok))
    time.sleep(3)

    # ---- 3) aborted stream frees slot ----
    before = metrics_running(gw, tok)
    req = urllib.request.Request(gw + "/v1/chat/completions", data=chat_body(3000, stream=True),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + tok})
    r = urllib.request.urlopen(req, timeout=60)
    got_first = b""
    t0 = time.time()
    while time.time() - t0 < 30:
        chunk = r.fp.read(256)
        if chunk:
            got_first += chunk
            break
    r.close()  # abort the stream
    # a 3000-token stream would keep the engine busy for ~60 s; if the abort
    # propagates, num_requests_running returns to 0 within a few seconds.
    samples = []
    t_abort = time.time()
    while time.time() - t_abort < 20:
        time.sleep(0.5)
        samples.append(metrics_running(gw, tok))
    dropped = any(x == 0.0 for x in samples[:20])
    st, _, _ = call(gw, tok, chat_body(8), timeout=60)
    fails += check("aborted stream frees slot",
                   dropped and st == 200,
                   "running before=%s samples=%s followup=%s first_bytes=%d" %
                   (before, samples[:12], st, len(got_first)))

    # ---- 4) nginx reload during an in-flight stream ----
    long_body = {"model": "mel_llm",
                 "messages": [{"role": "user", "content": "Count slowly from 1 to 200 separated by spaces."}],
                 "max_tokens": 400, "temperature": 0, "stream": True,
                 "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(gw + "/v1/chat/completions", data=json.dumps(long_body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + toks[-1][1]})
    r = urllib.request.urlopen(req, timeout=180)
    reloaded = False
    events, text = 0, ""
    try:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data:") and line[5:].strip() != "[DONE]":
                events += 1
                if events == 3 and not reloaded:
                    p = subprocess.Popen(["nginx", "-s", "reload"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    p.communicate()
                    reloaded = True
                    print("   nginx reload issued after %d events" % events)
                try:
                    d = json.loads(line[5:].strip())
                    delta = ((d.get("choices") or [{}])[0].get("delta") or {}).get("content")
                    if delta:
                        text += delta
                except Exception:
                    pass
    except Exception as e:
        print("   stream error after reload: %r" % (e,))
    fails += check("nginx reload during stream", reloaded and events >= 10 and "1" in text,
                   "events=%d text_len=%d sample=%r" % (events, len(text), text[:30]))

    print("RESULT: %s (fails=%d)" % ("PASS" if fails == 0 else "FAIL", fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
