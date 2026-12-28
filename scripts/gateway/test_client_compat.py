#!/usr/bin/env python3
"""test_client_compat.py - client-parameter compatibility battery through the gateway.

Run on the master (python3.6). Opens with real requests to :9000 and checks
status + JSON error shape for the OpenAI-style parameters real clients send:
  developer role, max_completion_tokens, stream_options.include_usage, wrong
  model name (404), content list text part, n=2 (400), empty messages (400),
  invalid JSON (400), max_tokens over max_model_len (400), stop, top_k/min_p/
  repetition_penalty, parallel_tool_calls.
"""
import json
import sys
import urllib.error
import urllib.request

GW = "http://127.0.0.1:9000"
TOKENS_FILE = "/local_opt/lab-vllm-gateway/config/students_tokens.json"


def load_token():
    with open(TOKENS_FILE) as fh:
        d = json.load(fh)
    for v in reversed(list(d["students"].values())):
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            return v["token"]
    raise SystemExit("no token")


TOK = load_token()
BASE = {"model": "mel_llm", "messages": [{"role": "user", "content": "Reply exactly with: OK"}],
        "max_tokens": 16, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}


def post(body, raw=None, timeout=120, stream=False):
    data = raw if raw is not None else json.dumps(body).encode()
    req = urllib.request.Request(GW + "/v1/chat/completions", data=data,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + TOK})
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def err_shape(raw):
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
        return isinstance(d.get("error"), dict) and bool(d["error"].get("message"))
    except Exception:
        return False


def main():
    fails = 0
    cases = [
        ("developer_role", dict(BASE, messages=[{"role": "developer", "content": "Be terse."},
                                                 {"role": "user", "content": "Reply exactly with: OK"}]), 200),
        ("max_completion_tokens", {"model": "mel_llm", "messages": [{"role": "user", "content": "Reply exactly with: OK"}],
                                   "max_completion_tokens": 16, "temperature": 0,
                                   "chat_template_kwargs": {"enable_thinking": False}}, 200),
        ("wrong_model_name", dict(BASE, model="gpt-4o-mini"), 404),
        ("content_list_text", dict(BASE, messages=[{"role": "user", "content": [{"type": "text", "text": "Reply exactly with: OK"}]}]), 200),
        ("n_2", dict(BASE, n=2), 400),
        ("empty_messages", {"model": "mel_llm", "messages": [], "max_tokens": 16}, 400),
        ("max_tokens_too_big", dict(BASE, max_tokens=330000), 400),
        ("stop_seq", dict(BASE, stop=["X"]), 200),
        ("sampling_knobs", dict(BASE, top_k=20, min_p=0.05, repetition_penalty=1.05), 200),
        ("parallel_tool_calls", dict(BASE, tools=[{"type": "function", "function": {"name": "f", "description": "f",
                                                                                  "parameters": {"type": "object", "properties": {}}}}],
                                     tool_choice="auto", parallel_tool_calls=True), 200),
    ]
    for name, body, want in cases:
        st, raw = post(body)
        if st == want and (st == 200 or err_shape(raw)):
            print("[PASS] %-22s -> %s" % (name, st))
        else:
            print("[FAIL] %-22s -> %s (want %s) %r" % (name, st, want, raw[:120]))
            fails += 1

    # invalid JSON
    st, raw = post(None, raw=b'{"model": "mel_llm", "messages": [}')
    if st == 400 and err_shape(raw):
        print("[PASS] %-22s -> 400 json" % "bad_json")
    else:
        print("[FAIL] %-22s -> %s %r" % ("bad_json", st, raw[:120]))
        fails += 1

    # stream_options.include_usage returns usage chunk
    body = dict(BASE, max_tokens=8, stream=True, stream_options={"include_usage": True})
    data = json.dumps(body).encode()
    req = urllib.request.Request(GW + "/v1/chat/completions", data=data,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + TOK})
    got_usage = False
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            for line in r:
                s = line.decode("utf-8", "replace").strip()
                if s.startswith("data:") and s[5:].strip() != "[DONE]":
                    d = json.loads(s[5:].strip())
                    if d.get("usage"):
                        got_usage = True
        print("[%s] %-22s -> usage_chunk=%s" % ("PASS" if got_usage else "FAIL", "stream_options_usage", got_usage))
        if not got_usage:
            fails += 1
    except Exception as e:
        print("[FAIL] stream_options_usage -> %r" % (e,))
        fails += 1

    print("RESULT: %s (fails=%d)" % ("PASS" if fails == 0 else "FAIL", fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
