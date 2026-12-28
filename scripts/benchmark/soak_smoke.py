#!/usr/bin/env python3
"""soak_smoke.py - short mixed-traffic soak through the public gateway (T7).

Run on the master:
    python3 scripts/benchmark/soak_smoke.py --duration 600 --workers 2

Workers (2) cycle a mix of realistic requests on 3 student tokens:
  plain chat, reasoning variants (none/off/minimal/medium/high), SSE stream,
  1-image chat, tool call, json_object mode.
Every 60 s a progress line is printed; at the end a summary line and
/tmp/soak_smoke_result.json. Any HTTP status other than 200 is counted by type.
"""
import argparse
import base64
import json
import random
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib

GW = "http://127.0.0.1:9000"
TOKENS_FILE = "/local_opt/lab-vllm-gateway/config/students_tokens.json"


def load_tokens(n=3):
    with open(TOKENS_FILE) as fh:
        d = json.load(fh)
    out = [v["token"] for v in d["students"].values() if isinstance(v, dict) and v.get("enabled") and v.get("token")]
    return out[:n] if len(out) >= n else out


def png_url(color=(0, 0, 255)):
    w = h = 32
    row = b"\x00" + bytes(color) * w
    raw = row * h
    def ch(t, d_): return struct.pack(">I", len(d_)) + t + d_ + struct.pack(">I", zlib.crc32(t + d_) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


IMG_URL = png_url()

CASES = [
    ("plain", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 8,
               "chat_template_kwargs": {"enable_thinking": False}}),
    ("reason_none", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 16, "reasoning_effort": "none"}),
    ("reason_high", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 32, "reasoning_effort": "high"}),
    ("reason_medium", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 32, "reasoning_effort": "medium"}),
    ("reason_off", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 16, "reasoning_effort": "off"}),
    ("conflict", {"messages": [{"role": "user", "content": "Reply exactly: OK"}], "max_tokens": 16,
                  "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "high"}),
    ("stream", {"messages": [{"role": "user", "content": "Count 1 to 8 separated by spaces."}], "max_tokens": 24,
                "stream": True, "chat_template_kwargs": {"enable_thinking": False}}),
    ("image", {"messages": [{"role": "user", "content": [
        {"type": "text", "text": "What colour? one word."},
        {"type": "image_url", "image_url": {"url": IMG_URL}}]}], "max_tokens": 8,
        "chat_template_kwargs": {"enable_thinking": False}}),
    ("tool", {"messages": [{"role": "user", "content": "What is the weather in Taipei? use the tool."}],
              "tools": [{"type": "function", "function": {"name": "get_weather", "description": "weather",
                         "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}],
              "tool_choice": "auto", "max_tokens": 48, "reasoning_effort": "none"}),
    ("json_obj", {"messages": [{"role": "user", "content": "Return JSON with ok=true."}], "max_tokens": 32,
                  "response_format": {"type": "json_object"}, "chat_template_kwargs": {"enable_thinking": False}}),
]

lock = threading.Lock()
counts = {}       # (case, status) -> n
lat = {}
stop_flag = threading.Event()


def hit(gw, token, body, timeout=180):
    b = dict(body)
    b["model"] = "mel_llm"
    b["temperature"] = 0
    r = urllib.request.Request(gw + "/v1/chat/completions", data=json.dumps(b).encode(),
                               headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            resp.read()
            return resp.status, time.time() - t0
    except urllib.error.HTTPError as e:
        e.read()
        return e.code, time.time() - t0
    except Exception:
        return 599, time.time() - t0


def worker(gw, tokens, idx, duration):
    rnd = random.Random(1000 + idx)
    tok = tokens[idx % len(tokens)]
    end = time.time() + duration
    while time.time() < end and not stop_flag.is_set():
        name, body = rnd.choice(CASES)
        st, el = hit(gw, tok, body)
        with lock:
            counts[(name, st)] = counts.get((name, st), 0) + 1
            lat.setdefault(name, []).append(el)
        time.sleep(rnd.uniform(1.0, 3.0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default=GW)
    ap.add_argument("--duration", type=int, default=600)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    tokens = load_tokens(3)
    print("soak start duration=%ds workers=%d tokens=%d" % (args.duration, args.workers, len(tokens)), flush=True)
    t0 = time.time()
    ts = [threading.Thread(target=worker, args=(args.gateway, tokens, i, args.duration)) for i in range(args.workers)]
    for t in ts:
        t.start()
    while any(t.is_alive() for t in ts):
        time.sleep(30)
        with lock:
            tot = sum(counts.values())
            bad = sum(v for (c, s), v in counts.items() if s != 200)
        print("progress t=%ds total=%d non200=%d" % (int(time.time() - t0), tot, bad), flush=True)
    for t in ts:
        t.join()
    total = sum(counts.values())
    bad_by = {"%s:%s" % (c, s): v for (c, s), v in counts.items() if s != 200}
    summary = {
        "duration_s": int(time.time() - t0), "total": total,
        "non200_total": sum(bad_by.values()), "non200": bad_by,
        "counts": {"%s:%s" % (c, s): v for (c, s), v in sorted(counts.items())},
        "latency_avg_s": {k: round(sum(v) / len(v), 2) for k, v in lat.items()},
        "latency_max_s": {k: round(max(v), 2) for k, v in lat.items()},
    }
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    try:
        open("/tmp/soak_smoke_result.json", "w").write(json.dumps(summary, ensure_ascii=False))
    except Exception:
        pass
    return 0 if summary["non200_total"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
