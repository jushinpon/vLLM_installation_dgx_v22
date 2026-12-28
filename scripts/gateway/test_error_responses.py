#!/usr/bin/env python3
"""test_error_responses.py - gateway-level error bodies must be OpenAI-style JSON.

Run on the master (python3.6). Checks real responses from the live gateway:
  * 401 (no token / bad token) on /v1/... and /metrics -> application/json + error.message
  * 429 (rate limit burst) -> JSON body with error.message, Retry-After header; token recovers
  * 413 (body over 100 MB declared) -> JSON body
  * optional --expect-502: with backend down, a chat call returns JSON 502
No secret is printed; the token is read from the gateway config at runtime.
"""
import argparse
import base64
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request

GW = "http://127.0.0.1:9000"
TOKENS_FILE = "/local_opt/lab-vllm-gateway/config/students_tokens.json"


def load_token():
    with open(TOKENS_FILE) as fh:
        d = json.load(fh)
    studs = d.get("students", {})
    # pick the last enabled student so a burst does not disturb the busiest token
    names = list(studs)
    for name in reversed(names):
        v = studs[name]
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            return name, v["token"]
    raise SystemExit("no enabled student token found")


def get(url, token=None, timeout=15):
    hdr = {"Authorization": "Bearer " + token} if token else {}
    req = urllib.request.Request(url, headers=hdr)
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def is_json_err(body, status):
    try:
        d = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        return None, "not json: %r" % body[:80]
    err = d.get("error")
    if isinstance(err, dict):
        return err, "error.message=%r code=%r" % ((err.get("message") or "")[:70], err.get("code"))
    return None, "error field not object: %r" % (err,)


def check(name, ok, detail):
    print("[%s] %s -> %s" % ("PASS" if ok else "FAIL", name, detail))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default=GW)
    ap.add_argument("--expect-502", action="store_true")
    ap.add_argument("--skip-burst", action="store_true")
    args = ap.parse_args()
    gw = args.gateway
    fails = 0

    # --- 401 no token (JSON + content-type) ---
    st, hdr, body = get(gw + "/v1/models")
    ct = hdr.get("Content-Type") or hdr.get("content-type") or ""
    err, det = is_json_err(body, st)
    ok = st == 401 and "application/json" in ct and err is not None
    fails += 0 if check("401 /v1/models no token json", ok, "%s ct=%s %s" % (st, ct, det)) else 1

    st, hdr, body = get(gw + "/metrics")
    ct = hdr.get("Content-Type") or hdr.get("content-type") or ""
    err, det = is_json_err(body, st)
    ok = st == 401 and "application/json" in ct and err is not None
    fails += 0 if check("401 /metrics no token json", ok, "%s ct=%s %s" % (st, ct, det)) else 1

    st, hdr, body = get(gw + "/v1/models", token="not-a-real-token-xyz")
    ct = hdr.get("Content-Type") or hdr.get("content-type") or ""
    err, det = is_json_err(body, st)
    ok = st == 401 and "application/json" in ct and err is not None
    fails += 0 if check("401 /v1/models bad token json", ok, "%s ct=%s %s" % (st, ct, det)) else 1

    # --- 413 declared body > 100 MB (raw socket so nothing is actually uploaded) ---
    s = socket.create_connection(("127.0.0.1", 9000), timeout=10)
    req = ("POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:9000\r\n"
           "Content-Type: application/json\r\nContent-Length: 104857601\r\n"
           "Authorization: Bearer " + load_token()[1] + "\r\nConnection: close\r\n\r\n").encode()
    s.sendall(req)
    time.sleep(0.3)
    data = b""
    try:
        while True:
            part = s.recv(65536)
            if not part:
                break
            data += part
            if len(data) > 4096:
                break
    except Exception:
        pass
    s.close()
    head, _, rbody = data.partition(b"\r\n\r\n")
    status_line = head.split(b"\r\n", 1)[0].decode("utf-8", "replace")
    err, det = is_json_err(rbody, None)
    ok = "413" in status_line and err is not None
    fails += 0 if check("413 >100MB json", ok, "%s %s" % (status_line, det)) else 1

    # --- 429 rate limit burst (only if asked; consumes one token's minute) ---
    if not args.skip_burst:
        name, tok = load_token()
        codes = []
        last = None
        for i in range(45):
            st, hdr, body = get(gw + "/v1/models", token=tok)
            codes.append(st)
            last = (st, hdr, body)
            if st == 429:
                break
        st, hdr, body = last
        ct = hdr.get("Content-Type") or hdr.get("content-type") or ""
        ra = hdr.get("Retry-After") or hdr.get("retry-after")
        err, det = is_json_err(body, st)
        ok = st == 429 and "application/json" in ct and err is not None and ra is not None
        fails += 0 if check("429 burst json", ok, "codes_tail=%s ct=%s Retry-After=%s %s" % (codes[-6:], ct, ra, det)) else 1
        # token must recover once the 60 r/m window passes
        recovered = False
        t0 = time.time()
        while time.time() - t0 < 150:
            time.sleep(5)
            st, _, _ = get(gw + "/v1/models", token=tok)
            if st == 200:
                recovered = True
                break
        fails += 0 if check("429 recovery", recovered, "recovered_after=%.0fs" % (time.time() - t0)) else 1

    # --- optional 502 JSON when backend is down ---
    if args.expect_502:
        body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 4}).encode()
        req = urllib.request.Request(gw + "/v1/chat/completions", data=body,
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer " + load_token()[1]})
        try:
            r = urllib.request.urlopen(req, timeout=30)
            st, rb = r.status, r.read()
            hdr = dict(r.headers)
        except urllib.error.HTTPError as e:
            st, rb, hdr = e.code, e.read(), dict(e.headers)
        ct = hdr.get("Content-Type") or hdr.get("content-type") or ""
        err, det = is_json_err(rb, st)
        ok = st == 502 and "application/json" in ct and err is not None
        fails += 0 if check("502 upstream down json", ok, "%s ct=%s %s" % (st, ct, det)) else 1

    print("RESULT: %s (fails=%d)" % ("PASS" if fails == 0 else "FAIL", fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
