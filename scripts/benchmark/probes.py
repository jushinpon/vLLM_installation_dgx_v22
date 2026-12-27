#!/usr/bin/env python3
"""probes.py (python3.6) - correctness probes against an OpenAI-compat endpoint (raw candidate, no auth)."""
import json, sys, time, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://node13:8011"


def post(path, payload, timeout=180, stream=False):
    req = urllib.request.Request(BASE.rstrip("/") + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return r.status, raw, time.time() - t0


def main():
    res = {}
    st, raw, _ = post("/v1/chat/completions", {"model": "mel_llm", "messages": [{"role": "user", "content": "Reply exactly with: OK"}],
                                              "max_tokens": 16, "temperature": 0, "reasoning_effort": "none"})
    d = json.loads(raw)
    msg = d["choices"][0]["message"]
    res["chat_ok"] = (st == 200 and "OK" in (msg.get("content") or ""))

    st, raw, _ = post("/v1/chat/completions", {"model": "mel_llm", "messages": [{"role": "user", "content": "Compute 17*23. Answer with the number only."}],
                                              "max_tokens": 64, "temperature": 0, "reasoning_effort": "none"})
    txt = json.loads(raw)["choices"][0]["message"].get("content") or ""
    res["math_391"] = "391" in txt
    res["math_sample"] = txt[:80]

    st, raw, _ = post("/v1/chat/completions", {"model": "mel_llm", "messages": [{"role": "user", "content": "What is the weather in Taipei? Use the tool."}],
                                              "tools": [{"type": "function", "function": {"name": "get_weather", "description": "get weather",
                                                                                          "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}],
                                              "tool_choice": "auto", "max_tokens": 64, "temperature": 0, "reasoning_effort": "none"})
    tm = json.loads(raw)["choices"][0]["message"]
    tc = tm.get("tool_calls") or []
    res["tool_call_ok"] = bool(tc) and tc[0]["function"]["name"] == "get_weather"
    res["tool_call_n"] = len(tc)

    st, raw, _ = post("/v1/chat/completions", {"model": "mel_llm", "messages": [{"role": "user", "content": "Solve 17*23 step by step."}],
                                              "max_tokens": 128, "temperature": 0, "reasoning_effort": "high"})
    tm = json.loads(raw)["choices"][0]["message"]
    rc = tm.get("reasoning_content") or tm.get("reasoning") or ""
    res["thinking_ok"] = len(str(rc)) > 0
    res["thinking_chars"] = len(str(rc))

    # streaming
    body = {"model": "mel_llm", "messages": [{"role": "user", "content": "Count 1 to 3."}], "max_tokens": 32, "temperature": 0,
            "reasoning_effort": "none", "stream": True}
    req = urllib.request.Request(BASE.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    chunks = 0
    with urllib.request.urlopen(req, timeout=120) as r:
        for line in r:
            s = line.decode("utf-8", "replace").strip()
            if s.startswith("data:") and "[DONE]" not in s:
                chunks += 1
    res["stream_ok"] = chunks > 0
    res["stream_chunks"] = chunks

    # JSON mode
    st, raw, _ = post("/v1/chat/completions", {"model": "mel_llm", "messages": [{"role": "user", "content": "Return JSON: {\"answer\": 42}"}],
                                              "max_tokens": 64, "temperature": 0, "reasoning_effort": "none",
                                              "response_format": {"type": "json_object"}})
    txt = json.loads(raw)["choices"][0]["message"].get("content") or ""
    try:
        json.loads(txt)
        res["json_mode_ok"] = True
    except Exception:
        res["json_mode_ok"] = False
    res["json_sample"] = txt[:80]

    print(json.dumps(res, indent=2))
    ok = all([res["chat_ok"], res["math_391"], res["tool_call_ok"], res["thinking_ok"], res["stream_ok"], res["json_mode_ok"]])
    print("PROBES", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
