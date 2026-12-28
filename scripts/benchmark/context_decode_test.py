import json, time, urllib.request

URL = "http://node13:8000/v1/chat/completions"
FILLER = ("The quick brown fox jumps over the lazy dog near the quiet river bank while the sun sets "
          "behind the distant hills and birds return to their nests. ")

def run(target_tokens, label, temp=1.0):
    text = "Repeat the following story, then explain its meaning in 60 words.\n\n" + (FILLER * (target_tokens // 20 + 1))
    payload = {"model": "mel_llm", "stream": True, "stream_options": {"include_usage": True},
               "max_tokens": 220, "temperature": temp, "top_p": 0.95, "top_k": 20,
               "chat_template_kwargs": {"enable_thinking": False},
               "messages": [{"role": "user", "content": text}]}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time(); first = None; last = None; content_chunks = 0; usage = None
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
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
                if ch and (ch[0].get("delta") or {}).get("content") is not None and (ch[0].get("delta") or {}).get("content") != "":
                    if first is None:
                        first = time.time()
                    last = time.time(); content_chunks += 1
    except urllib.error.HTTPError as e:
        print(label, "HTTP", e.code, e.read().decode()[:200]); return
    if usage and first:
        ct = usage.get("completion_tokens") or 0
        pt = usage.get("prompt_tokens") or 0
        dec = ct / max(1e-6, (last - first))
        print(f"{label}: prompt_tokens={pt} completion_tokens={ct} ttft={first-t0:.2f}s total={last-t0:.2f}s decode_tok_s={dec:.1f}")

for tgt in (200, 4000, 8000, 16000, 32000, 64000):
    run(tgt, f"ctx~{tgt}")
