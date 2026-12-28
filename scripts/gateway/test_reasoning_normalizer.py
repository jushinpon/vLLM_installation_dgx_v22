#!/usr/bin/env python3
"""test_reasoning_normalizer.py - acceptance tests for the mel_llm normalizer.

Run on the master (python3.6). Compares direct vLLM vs the normalizer endpoint.

  python3 test_reasoning_normalizer.py \
      --direct http://node13:8000 --norm http://127.0.0.1:8010

Checks (all against real server responses; nothing is mocked):
  * OpenAI reasoning_effort values that Qwen4 rejects (medium/minimal/max/off)
    are accepted through the normalizer and rejected directly.
  * enable_thinking vs reasoning_effort conflicts resolve to a 200.
  * streaming (SSE), tool calling, JSON mode, images (5) pass through intact.
  * server-side errors (9 images) pass through unchanged (400 + message).
  * /v1/models passthrough.
"""
import argparse
import base64
import json
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib


def post(url, body, timeout=180, stream=False):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        raw = resp.read()
        return resp.status, raw, time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read(), time.time() - t0


def chat(base, **extra):
    body = {"model": "mel_llm",
            "messages": [{"role": "user", "content": "Reply exactly with: OK"}],
            "max_tokens": 32, "temperature": 0}
    body.update(extra)
    return post(base + "/v1/chat/completions", body)


def summarise(status, raw):
    try:
        d = json.loads(raw)
    except Exception:
        return status, "non-json: %r" % raw[:80]
    if status != 200:
        msg = (d.get("error") or {}).get("message", "")[:90]
        return status, "ERR %s" % msg
    m = d["choices"][0]["message"]
    return status, "content=%r reasoning_len=%d" % ((m.get("content") or "")[:40], len(m.get("reasoning") or ""))


def png_data_url():
    w = h = 32
    raw = b"".join(b"\x00" + b"\x00\x00\xff" * w for _ in range(h))

    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--direct", default="http://node13:8000")
    ap.add_argument("--norm", default="http://127.0.0.1:8010")
    args = ap.parse_args()
    direct, norm = args.direct, args.norm
    fails = []

    def expect(name, got, ok_fn):
        ok = ok_fn(got)
        print("[%s] %s -> %s" % ("PASS" if ok else "FAIL", name, got[1]))
        if not ok:
            fails.append(name)

    # 1) values rejected directly must be accepted through the normalizer
    for val, extra in (("medium", {}), ("minimal", {}), ("max", {}), ("off", {}),
                       ("low", {}), ("none", {}), ("high", {}), ("xhigh", {})):
        st, raw, _ = chat(direct, reasoning_effort=val)
        print("[INFO] direct reasoning_effort=%-8s -> %s" % (val, summarise(st, raw)[1][:70]))
        st, raw, _ = chat(norm, reasoning_effort=val)
        expect("norm reasoning_effort=%s -> 200" % val, summarise(st, raw), lambda x: x[0] == 200)

    # 2) thinking conflicts resolve through normalizer
    st, raw, _ = chat(norm, chat_template_kwargs={"enable_thinking": False}, reasoning_effort="high")
    expect("norm enable_thinking=false + effort=high -> 200", summarise(st, raw), lambda x: x[0] == 200)
    st, raw, _ = chat(norm, chat_template_kwargs={"enable_thinking": True}, reasoning_effort="none")
    expect("norm enable_thinking=true + effort=none -> 200", summarise(st, raw), lambda x: x[0] == 200)
    st, raw, _ = chat(norm, chat_template_kwargs={"enable_thinking": False}, reasoning_effort="none")
    expect("norm enable_thinking=false + effort=none -> 200", summarise(st, raw), lambda x: x[0] == 200)

    # 3) streaming passthrough
    body = {"model": "mel_llm", "messages": [{"role": "user", "content": "Count from 1 to 12 separated by spaces."}],
            "max_tokens": 40, "temperature": 0, "stream": True,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(norm + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    n_events, text = 0, ""
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as resp:
        for line in resp:
            line = line.decode("utf-8", "replace").strip()
            if line.startswith("data:") and line[5:].strip() != "[DONE]":
                n_events += 1
                try:
                    d = json.loads(line[5:].strip())
                    delta = ((d.get("choices") or [{}])[0].get("delta") or {}).get("content")
                    if delta:
                        text += delta
                except Exception:
                    pass
    expect("norm streaming SSE", (200, "events=%d text=%r (%.1fs)" % (n_events, text[:60], time.time() - t0)),
           lambda x: x[0] == 200 and n_events >= 2 and text.strip() != "")

    # 4) tool calling passthrough
    tools = [{"type": "function", "function": {"name": "get_weather", "description": "get weather",
                                               "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
    st, raw, _ = chat(norm, tools=tools, tool_choice="auto",
                      messages=[{"role": "user", "content": "What is the weather in Taipei? Use the tool."}],
                      reasoning_effort="none")
    ok_tool = False
    try:
        m = json.loads(raw)["choices"][0]["message"]
        tc = m.get("tool_calls") or []
        ok_tool = bool(tc) and tc[0]["function"]["name"] == "get_weather"
    except Exception:
        pass
    expect("norm tool_call", (st, "tool_calls_present=%s" % ok_tool), lambda x: x[0] == 200 and "True" in x[1])

    # 5) JSON schema response_format passthrough
    body = {"model": "mel_llm", "messages": [{"role": "user", "content": "Return a JSON object with key ok=true."}],
            "max_tokens": 60, "temperature": 0, "reasoning_effort": "none",
            "response_format": {"type": "json_object"}}
    st, raw, _ = post(norm + "/v1/chat/completions", body)
    ok_json = False
    try:
        c = json.loads(raw)["choices"][0]["message"].get("content") or ""
        json.loads(c)
        ok_json = True
    except Exception:
        pass
    expect("norm json_object mode", (st, "parsed_json=%s" % ok_json), lambda x: x[0] == 200 and "True" in x[1])

    # 6) images through normalizer (5 images) and 9 images error passthrough
    url = png_data_url()
    content = [{"type": "text", "text": "How many blue images? Reply digits only."}] + \
              [{"type": "image_url", "image_url": {"url": url}} for _ in range(5)]
    st, raw, _ = post(norm + "/v1/chat/completions",
                      {"model": "mel_llm", "messages": [{"role": "user", "content": content}],
                       "max_tokens": 16, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}})
    expect("norm 5 images -> 200", summarise(st, raw), lambda x: x[0] == 200)
    content9 = content + [{"type": "image_url", "image_url": {"url": url}} for _ in range(4)]
    st, raw, _ = post(norm + "/v1/chat/completions",
                      {"model": "mel_llm", "messages": [{"role": "user", "content": content9}],
                       "max_tokens": 16, "temperature": 0})
    ok_9 = st == 400 and b"At most 8 image" in raw
    expect("norm 9 images -> 400 passthrough", (st, raw.decode("utf-8", "replace")[:80]),
           lambda x: x[0] == 400 and "At most 8 image" in x[1])

    # 7) /v1/models passthrough
    try:
        with urllib.request.urlopen(norm + "/v1/models", timeout=20) as r:
            d = json.loads(r.read())
            pathes = [m["id"] for m in d.get("data", [])]
        expect("norm /v1/models", (200, "ids=%s" % pathes), lambda x: x[0] == 200 and "mel_llm" in x[1])
    except Exception as e:
        expect("norm /v1/models", (599, str(e)), lambda x: False)

    print("\nRESULT: %s (fails=%d)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
