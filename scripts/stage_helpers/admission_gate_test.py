#!/usr/bin/env python3
"""S11 admission gate tests (run on master, python3.6)."""
import concurrent.futures
import http.client
import json
import socket
import sys
import time
import urllib.request

GATE = "127.0.0.1"
PORT = 8009


def secrets():
    d = {}
    for line in open("/root/.bifrost_secrets"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v
    return d


VK = secrets().get("BIFROST_INTERNAL_VK", "")


def post_chat(student, max_tokens=8, stream=False, timeout=180):
    body = json.dumps({
        "model": "mel_llm",
        "messages": [{"role": "user", "content": "Reply exactly with: OK"}],
        "max_tokens": max_tokens, "temperature": 0, "reasoning_effort": "none",
        "stream": stream,
    }).encode()
    c = http.client.HTTPConnection(GATE, PORT, timeout=timeout)
    c.request("POST", "/v1/chat/completions", body=body, headers={
        "Content-Type": "application/json", "x-bf-vk": VK, "X-Student-ID": student})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data[:200]


def state():
    with urllib.request.urlopen("http://%s:%d/_admission/state" % (GATE, PORT), timeout=5) as r:
        return json.loads(r.read().decode())


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "basic"):
        st, d = post_chat("smoke", 8)
        print("basic", st, d[:80])
    if mode in ("all", "overload"):
        t0 = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=40) as ex:
            futs = [ex.submit(post_chat, "stu%02d" % i, 8) for i in range(40)]
            res = [f.result() for f in futs]
        codes = {}
        for st, _ in res:
            codes[st] = codes.get(st, 0) + 1
        print("overload_distinct_students", codes, "elapsed_s", round(time.time() - t0, 1))
        print("sample_err", [d[:120] for st, d in res if st >= 400][:2])
    if mode in ("all", "student"):
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            futs = [ex.submit(post_chat, "one_student", 8) for _ in range(10)]
            res = [f.result() for f in futs]
        codes = {}
        for st, _ in res:
            codes[st] = codes.get(st, 0) + 1
        print("one_student_10x", codes)
    if mode in ("all", "cancel"):
        # long stream, disconnect early, observe release
        body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": "Write a 5000 word essay."}],
                           "max_tokens": 2000, "temperature": 0, "stream": True, "reasoning_effort": "none"}).encode()
        c = http.client.HTTPConnection(GATE, PORT, timeout=60)
        c.request("POST", "/v1/chat/completions", body=body, headers={
            "Content-Type": "application/json", "x-bf-vk": VK, "X-Student-ID": "cancel_student"})
        r = c.getresponse()
        got = r.read(200)
        print("cancel_stream_first_bytes", len(got), "state_during", state())
        c.close()  # abrupt client disconnect
        t0 = time.time()
        while time.time() - t0 < 20:
            st = state()
            if st["running"] == 0 and st["queued"] == 0:
                break
            time.sleep(0.5)
        print("cancel_state_after_%.1fs" % (time.time() - t0), state())
    if mode in ("all", "tokens"):
        # long max_tokens to show token accounting
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f = ex.submit(post_chat, "tok_student", 3000)
            time.sleep(1.0)
            print("state_mid_request", state())
            print("tok_result", f.result()[0])


if __name__ == "__main__":
    main()
