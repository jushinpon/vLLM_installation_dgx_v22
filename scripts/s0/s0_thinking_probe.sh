#!/usr/bin/env bash
# S0-AT07 thinking probe: inspect whether reasoning_content/thinking is emitted.
set -u
GW="${GW:-http://127.0.0.1:9000}"
TOKFILE="/local_opt/lab-vllm-gateway/config/students_tokens.json"
TOK=$(python3 - "$TOKFILE" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
for k,v in d.get('students',{}).items():
    if isinstance(v,dict) and v.get('enabled') and v.get('token'):
        print(v['token']); break
PY
)
[ -n "$TOK" ] || { echo '{"error":"no token"}'; exit 2; }
CH="$GW/v1/chat/completions"

echo "=== A: enable_thinking=true ==="
curl -s -m 180 -H "Authorization: Bearer ***" -H 'Content-Type: application/json' \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"How many r in strawberry? Answer with the number only."}],"max_tokens":2000,"temperature":0,"chat_template_kwargs":{"enable_thinking":true}}' \
  "$CH" | python3 -c '
import sys,json
raw=sys.stdin.read()
try: d=json.loads(raw)
except Exception as e:
    print("PARSE_ERROR", e, "RAW:", raw[:500]); raise SystemExit
print("top keys:", list(d.keys()))
ch=(d.get("choices") or [{}])[0].get("message",{})
print("message keys:", list(ch.keys()))
print("content:", repr((ch.get("content") or "")[:200]))
for k,v in ch.items():
    if isinstance(v,str) and len(v)>30:
        print(f"  field {k}: len={len(v)} preview={v[:150]!r}")
print("usage:", json.dumps(d.get("usage"))[:400])
'

echo "=== B: reasoning_effort=high + enable_thinking=true ==="
curl -s -m 180 -H "Authorization: Bearer ***" -H 'Content-Type: application/json' \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"How many r in strawberry? Answer with the number only."}],"max_tokens":2000,"temperature":0,"reasoning_effort":"high","chat_template_kwargs":{"enable_thinking":true}}' \
  "$CH" | python3 -c '
import sys,json
raw=sys.stdin.read()
try: d=json.loads(raw)
except Exception as e:
    print("PARSE_ERROR", e, "RAW:", raw[:500]); raise SystemExit
print("top keys:", list(d.keys()))
ch=(d.get("choices") or [{}])[0].get("message",{})
print("message keys:", list(ch.keys()))
print("content:", repr((ch.get("content") or "")[:100]))
print("usage:", json.dumps(d.get("usage"))[:400])
'