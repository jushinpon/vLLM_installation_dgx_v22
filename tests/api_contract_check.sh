#!/usr/bin/env bash
# S01 API contract regression check — run on master (cluster195).
#   bash tests/api_contract_check.sh [--out evidence/S01/contract_run.json]
# Never prints student tokens. Exit 0 = PASS, 1 = FAIL.
set -u
OUT=""
while [ $# -gt 0 ]; do
  case "$1" in --out=*) OUT="${1#*=}";; *) echo "unknown arg: $1" >&2; exit 2;; esac
  shift
done

GW="${GW:-http://127.0.0.1:9000}"
TOKFILE="/local_opt/lab-vllm-gateway/config/students_tokens.json"
TOK="${VLLM_API_KEY:-}"
if [ -z "$TOK" ] && [ -r "$TOKFILE" ]; then
  TOK=$(python3 - "$TOKFILE" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
for k,v in d.get('students',{}).items():
    if isinstance(v,dict) and v.get('enabled') and v.get('token'):
        print(v['token']); break
PY
)
fi
[ -n "$TOK" ] || { echo "FAIL: no enabled student token available"; exit 1; }

results=()
pass=0; fail=0
check() { # name expected actual
  local name="$1" exp="$2" act="$3"
  if [ "$exp" = "$act" ]; then results+=("{\"test\":\"$name\",\"expected\":\"$exp\",\"actual\":\"$act\",\"result\":\"PASS\"}"); pass=$((pass+1));
  else results+=("{\"test\":\"$name\",\"expected\":\"$exp\",\"actual\":\"$act\",\"result\":\"FAIL\"}"); fail=$((fail+1)); fi
}
code() { curl -s -o /dev/null -w '%{http_code}' -m 20 "$@"; }
body() { curl -s -m 20 "$@"; }

check "healthz_noauth" 200 "$(code $GW/healthz)"
check "models_noauth" 401 "$(code $GW/v1/models)"
check "metrics_noauth" 401 "$(code $GW/metrics)"
check "models_bad_token" 401 "$(code -H 'Authorization: Bearer not-a-real-token' $GW/v1/models)"
check "models_valid_token" 200 "$(code -H "Authorization: Bearer $TOK" $GW/v1/models)"
check "metrics_valid_token" 200 "$(code -H "Authorization: Bearer $TOK" $GW/metrics)"

alias_ok=$([ "$(body -H "Authorization: Bearer $TOK" $GW/v1/models | python3 -c 'import sys,json; d=json.load(sys.stdin); print(",".join(m["id"] for m in d.get("data",[])))' 2>/dev/null)" = "mel_llm" ] && echo 200 || echo mismatch)
check "public_model_alias" 200 "$alias_ok"

chat=$(curl -s -m 120 -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"Reply exactly with: OK"}],"max_tokens":16,"temperature":0,"chat_template_kwargs":{"enable_thinking":false}}' \
  $GW/v1/chat/completions | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["choices"][0]["message"]["content"].strip())' 2>/dev/null)
check "chat_completion" "OK" "$chat"

stream=$(curl -s -N -m 60 -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d '{"model":"mel_llm","messages":[{"role":"user","content":"Count 1 to 3."}],"max_tokens":1,"temperature":0,"stream":true,"chat_template_kwargs":{"enable_thinking":false}}' \
  $GW/v1/chat/completions | head -1 | grep -c '^data: ')
check "stream_sse" 1 "$([ "${stream:-0}" -ge 1 ] && echo 1 || echo 0)"

# non-destructive admin readouts
check "admin_help" 0 "$(cd /home/vLLM_installation_dgx_v22 && perl deploy_nginx_gateway_v022_qwen35b.pl help >/dev/null 2>&1; echo $?)"
check "nginx_conf_valid" 0 "$(nginx -t >/dev/null 2>&1; echo $?)"

echo "passed=$pass failed=$fail"
if [ -n "$OUT" ]; then
  mkdir -p "$(dirname "$OUT")"
  { printf '{"gateway":"%s","ran_at":"%s","passed":%d,"failed":%d,"tests":[%s]}\n' \
      "$GW" "$(date --iso-8601=seconds)" "$pass" "$fail" "$(IFS=,; echo "${results[*]}")" > "$OUT"; }
fi
[ "$fail" -eq 0 ]
