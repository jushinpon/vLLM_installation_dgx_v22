import json, time, urllib.request

URL = "http://node13:8000/v1/chat/completions"
PROMPT = "Write about 150 words explaining why the sky is blue."

def stream(sample_kwargs, template_kwargs, label, n=2):
    for i in range(n):
        payload = {"model": "mel_llm", "stream": True, "stream_options": {"include_usage": True},
                   "max_tokens": 400,
                   "messages": [{"role": "user", "content": PROMPT}]}
        payload.update(sample_kwargs)
        if template_kwargs:
            payload["chat_template_kwargs"] = template_kwargs
        req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        first = None; nchunks = 0; usage = None; last = None
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                for raw in r:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        d = json.loads(data)
                    except Exception:
                        continue
                    if d.get("usage"):
                        usage = d["usage"]
                    ch = d.get("choices") or []
                    if ch and (ch[0].get("delta") or {}).get("content"):
                        if first is None:
                            first = time.time()
                        nchunks += 1
                        last = time.time()
        except urllib.error.HTTPError as e:
            print(label, "HTTP", e.code, e.read().decode()[:200]); return
        if usage and first:
            out = usage.get("completion_tokens") or 0
            dec = out / max(1e-6, (last - first))
            print(f"{label} r{i}: ttft={first-t0:.2f}s total={last-t0:.2f}s completion_tokens={out} "
                  f"chunks={nchunks} decode_tok_s={dec:.1f}")
        else:
            print(label, "no usage", usage)

# 1. as our bench: deterministic, thinking off
stream({"temperature": 0.0, "top_p": 0.95, "top_k": 20}, {"enable_thinking": False}, "temp0_nothink")
# 2. Hermes fast mode default sampling (model generation_config defaults: temp1, top_k20, top_p.95), thinking off
stream({"temperature": 1.0, "top_p": 0.95, "top_k": 20}, {"enable_thinking": False}, "temp1_nothink")
# 3. thinking on
stream({"temperature": 0.6, "top_p": 0.95, "top_k": 20}, {"enable_thinking": True}, "temp0.6_think")
# 4. defaults only (no sampling params, no template kwargs)
stream({}, None, "defaults_only")
