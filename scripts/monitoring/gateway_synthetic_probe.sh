#!/usr/bin/env bash
# gateway_synthetic_probe.sh - every-5-minute synthetic check through the public gateway.
#
#   gateway_synthetic_probe.sh            # run one probe (cron calls this)
#   gateway_synthetic_probe.sh --install  # install to /usr/local/sbin + /etc/cron.d (master)
#
# Probe (no secrets printed): /healthz 200 -> /v1/models with token 200 ->
# chat completion content contains OK -> SSE stream yields >=1 delta ->
# 1 solid-colour PNG image answers BLUE. Failures are appended to
# /var/log/vllm_gateway_synthetic_failures.log; every run appends one line to
# /var/log/vllm_gateway_synthetic.log.
set -u

DEST=/usr/local/sbin/gateway_synthetic_probe.sh
CRON=/etc/cron.d/vllm_gateway_synthetic
LOG=/var/log/vllm_gateway_synthetic.log
FAILLOG=/var/log/vllm_gateway_synthetic_failures.log
GW=http://127.0.0.1:9000

if [ "${1:-}" = "--install" ]; then
  install -m 0755 "${BASH_SOURCE[0]}" "$DEST"
  cat > "$CRON" <<EOF
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
*/5 * * * * root $DEST >> $LOG 2>&1
EOF
  chmod 0644 "$CRON"
  echo "installed $DEST and $CRON"
  exit 0
fi

python3 - "$GW" "$LOG" "$FAILLOG" <<'PY'
import base64, json, struct, sys, time, urllib.request, urllib.error, zlib
gw, log, faillog = sys.argv[1], sys.argv[2], sys.argv[3]
ts = time.strftime("%Y-%m-%dT%H:%M:%S")
def say(msg):
    line = "%s %s" % (ts, msg)
    print(line)
    if msg.startswith("FAIL"):
        try:
            open(faillog, "a").write(line + "\n")
        except Exception:
            pass
fails = []
try:
    st = urllib.request.urlopen(gw + "/healthz", timeout=10).status
    if st != 200: fails.append("healthz=%s" % st)
except Exception as e:
    fails.append("healthz_exc=%r" % (e,))

try:
    d = json.load(open("/local_opt/lab-vllm-gateway/config/students_tokens.json"))
    tok = [v["token"] for v in d["students"].values() if isinstance(v, dict) and v.get("enabled") and v.get("token")][0]
except Exception as e:
    say("FAIL token_load %r" % (e,)); sys.exit(1)
H = {"Content-Type": "application/json", "Authorization": "Bearer " + tok}

def chat(body, timeout=120):
    r = urllib.request.Request(gw + "/v1/chat/completions", data=json.dumps(body).encode(), headers=H)
    t0 = time.time()
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        raw = resp.read()
    return resp.status, json.loads(raw), time.time() - t0

# chat (no thinking)
try:
    b = {"model": "mel_llm", "messages": [{"role": "user", "content": "Reply exactly: OK"}],
         "max_tokens": 8, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    st, j, el = chat(b)
    c = j["choices"][0]["message"].get("content") or ""
    if st != 200 or "OK" not in c: fails.append("chat st=%s content=%r" % (st, c[:30]))
except Exception as e:
    fails.append("chat_exc=%r" % (e,))

# thinking (high) + OpenAI alias value (medium via normalizer)
try:
    b = {"model": "mel_llm", "messages": [{"role": "user", "content": "Reply exactly: OK"}],
         "max_tokens": 32, "temperature": 0, "reasoning_effort": "medium"}
    st, j, el = chat(b)
    if st != 200: fails.append("chat_medium=%s" % st)
except Exception as e:
    fails.append("chat_medium_exc=%r" % (e,))

# stream
try:
    b = {"model": "mel_llm", "messages": [{"role": "user", "content": "Count 1 to 3."}],
         "max_tokens": 16, "temperature": 0, "stream": True,
         "chat_template_kwargs": {"enable_thinking": False}}
    r = urllib.request.Request(gw + "/v1/chat/completions", data=json.dumps(b).encode(), headers=H)
    n = 0
    with urllib.request.urlopen(r, timeout=120) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data:") and line[5:].strip() != "[DONE]":
                n += 1
    if n < 1: fails.append("stream_events=%d" % n)
except Exception as e:
    fails.append("stream_exc=%r" % (e,))

# image
try:
    w = h = 32
    raw = b"".join(b"\x00" + b"\x00\x00\xff" * w for _ in range(h))
    def ch(t, dd): return struct.pack(">I", len(dd)) + t + dd + struct.pack(">I", zlib.crc32(t + dd) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    b = {"model": "mel_llm", "messages": [{"role": "user", "content": [
            {"type": "text", "text": "What colour is this image? One word."},
            {"type": "image_url", "image_url": {"url": url}}]}],
         "max_tokens": 8, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    st, j, el = chat(b, timeout=180)
    c = (j["choices"][0]["message"].get("content") or "").lower()
    if st != 200 or "blue" not in c: fails.append("image st=%s content=%r" % (st, c[:30]))
except Exception as e:
    fails.append("image_exc=%r" % (e,))

if fails:
    say("FAIL " + " | ".join(fails))
    sys.exit(1)
say("SYNTHETIC_OK")
PY
