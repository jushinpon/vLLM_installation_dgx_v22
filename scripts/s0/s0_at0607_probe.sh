#!/usr/bin/env bash
# S0-AT06 / AT07 probes: alias identity, tool calling, thinking mode, negative auth.
# Prints compact JSON. Never prints tokens.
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

AUTH=(-H "Authorization: Bearer $TOK" -H 'Content-Type: application/json')
M="$GW/v1/models"
CH="$GW/v1/chat/completions"

# AT06: alias identity
models_json=$(curl -s -m 30 "${AUTH[@]}" "$M")
alias_check=$(printf '%s' "$models_json" | python3 -c '
import sys,json
d=json.load(sys.stdin)
data=d.get("data",[])
ids=sorted(m["id"] for m in data)
print("PASS" if ids==["mel_llm"] else "FAIL")
print(json.dumps({"count":len(data),"ids":ids},ensure_ascii=False))
')

# AT07a: tool calling
tool_json=$(curl -s -m 120 "${AUTH[@]}" "$CH" \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"Call the calculator tool with {\"a\":2,\"b\":3} and report the sum. Do not answer without calling it."}],"tools":[{"type":"function","function":{"name":"calculator","description":"Add two integers","parameters":{"type":"object","properties":{"a":{"type":"integer"},"b":{"type":"integer"}},"required":["a","b"]}}}],"max_tokens":512,"temperature":0,"chat_template_kwargs":{"enable_thinking":false}}' \
  | python3 -c '
import sys,json
try: d=json.load(sys.stdin)
except Exception: print("{\"result\":\"FAIL\",\"error\":\"parse\"}"); raise SystemExit
ch=(d.get("choices") or [{}])[0].get("message",{})
tc=ch.get("tool_calls")
ok=bool(tc) and any((t.get("function",{}).get("name")=="calculator") for t in tc)
print(json.dumps({"result":"PASS" if ok else "FAIL","has_tool_calls":bool(tc),"name":(tc[0]["function"]["name"] if tc else None),"args":(tc[0]["function"]["arguments"][:200] if tc else None),"content":(ch.get("content") or "")[:200]},ensure_ascii=False))
')

# AT07b: thinking mode
think_json=$(curl -s -m 180 "${AUTH[@]}" "$CH" \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"How many r in strawberry? Answer with the number only."}],"max_tokens":2000,"temperature":0,"chat_template_kwargs":{"enable_thinking":true}}' \
  | python3 -c '
import sys,json
try: d=json.load(sys.stdin)
except Exception: print("{\"result\":\"FAIL\",\"error\":\"parse\"}"); raise SystemExit
ch=(d.get("choices") or [{}])[0].get("message",{})
rc=ch.get("reasoning_content") or ch.get("thinking")
print(json.dumps({"result":"PASS" if rc else "NO_THINKING_FIELD","content":(ch.get("content") or "")[:200],"reasoning_len":len(rc or "")},ensure_ascii=False))
')

# negative auth
neg=$(curl -s -o /dev/null -w '%{http_code}' -m 30 -H 'Authorization: Bearer invalid-token-for-probe' \
  -H 'Content-Type: application/json' -d '{"model":"mel_llm","messages":[{"role":"user","content":"hi"}],"max_tokens":8}' "$CH")
noauth=$(curl -s -o /dev/null -w '%{http_code}' -m 30 "$GW/v1/models")

printf '{"at06_alias":"%s","at06_detail":%s,"at07_tool_calling":%s,"at07_thinking":%s,"neg_auth_bad_token_chat":%s,"noauth_models":%s}\n' \
  "$(printf '%s' "$alias_check" | head -1)" "$(printf '%s' "$alias_check" | tail -1)" "$tool_json" "$think_json" "$neg" "$noauth"