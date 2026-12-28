import base64, struct, zlib, json, time, urllib.request, urllib.error

W = H = 64
raw = b"".join(b"\x00" + b"\x00\x00\xff" * W for _ in range(H))


def ch(t, d):
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)


png = (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
       + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))
data_url = "data:image/png;base64," + base64.b64encode(png).decode()


def check(n, base="http://node13:8000", token=None):
    content = [{"type": "text", "text": "There are several identical tiny blue images. Reply with the exact number of images you received, digits only."}] + \
              [{"type": "image_url", "image_url": {"url": data_url}} for _ in range(n)]
    body = {"model": "mel_llm", "messages": [{"role": "user", "content": content}], "max_tokens": 32,
            "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    hdr = {"Content-Type": "application/json"}
    if token:
        hdr["Authorization"] = "Bearer " + token
    r = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode(), headers=hdr)
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(r, timeout=180)
        d = json.loads(resp.read())
        m = d["choices"][0]["message"]
        print("images=%d -> %d content=%r usage_prompt=%s (%.1fs)" % (
            n, resp.status, (m.get("content") or "")[:30], d.get("usage", {}).get("prompt_tokens"), time.time() - t0))
    except urllib.error.HTTPError as e:
        print("images=%d -> %d %s" % (n, e.code, e.read().decode()[:160]))


for n in (4, 5, 8, 9):
    check(n)

# also through the gateway (student token read locally on the master)
tokfile = "/local_opt/lab-vllm-gateway/config/students_tokens.json"
tok = None
try:
    dd = json.load(open(tokfile))
    for v in dd.get("students", {}).values():
        if isinstance(v, dict) and v.get("enabled") and v.get("token"):
            tok = v["token"]
            break
except Exception as e:
    print("token read err", e)
if tok:
    check(5, base="http://127.0.0.1:9000", token=tok)
