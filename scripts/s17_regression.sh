#!/usr/bin/env bash
# S17 regression, security and recovery checks — run on master AFTER S16 soak completes.
# Writes /root/s17_result.json, prints PASS/FAIL lines. Exit 0 only if all PASS.
set -u
OUT=/root/s17_result.json
results=(); pass=0; fail=0
chk() { local name="$1" exp="$2" act="$3"; local r; if [ "$exp" = "$act" ]; then r=PASS; pass=$((pass+1)); else r=FAIL; fail=$((fail+1)); fi
  results+=("{\"test\":\"$name\",\"expected\":\"$exp\",\"actual\":\"$act\",\"result\":\"$r\"}"); echo "$r $name expected=$exp actual=$act"; }

cd /home/vLLM_installation_dgx_v22
TOK=$(python3 - <<'PY'
import json
d=json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))
for k,v in sorted(d['students'].items()):
    if isinstance(v,dict) and v.get('enabled') and v.get('token') and not k.startswith('s16'):
        print(v['token']); break
PY
)
code() { curl -s -o /dev/null -w '%{http_code}' -m 10 "$@"; }
contract() { GW="$1" bash /root/api_contract_check.sh 2>&1 | tail -1; }

echo "== regression: contracts"
chk contract_9000 "passed=11 failed=0" "$(contract http://127.0.0.1:9000)"
chk contract_8008 "passed=11 failed=0" "$(contract http://127.0.0.1:8008)"
chk alias_models "mel_llm:560000" "$(curl -s -m 10 -H "Authorization: Bearer $TOK" http://127.0.0.1:9000/v1/models | python3 -c 'import sys,json;d=json.load(sys.stdin);print(",".join(m["id"]+":"+str(m.get("max_model_len")) for m in d["data"]))' 2>/dev/null)"

echo "== regression: inference features"
chk chat_9000 "200" "$(code -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{"model":"mel_llm","messages":[{"role":"user","content":"Reply exactly with: OK"}],"max_tokens":16,"temperature":0,"reasoning_effort":"none"}' http://127.0.0.1:9000/v1/chat/completions)"
chk stream_9000 "1" "$(curl -s -N -m 60 -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{"model":"mel_llm","messages":[{"role":"user","content":"Count 1 to 3."}],"max_tokens":8,"temperature":0,"stream":true,"reasoning_effort":"none"}' http://127.0.0.1:9000/v1/chat/completions | grep -c '^data: ' | awk '{print ($1>=1)?1:0}')"
chk tools_8008 "True" "$(curl -s -m 60 -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{"model":"mel_llm","messages":[{"role":"user","content":"Weather in Kaohsiung? use tool."}],"max_tokens":200,"temperature":0,"reasoning_effort":"none","tools":[{"type":"function","function":{"name":"get_weather","description":"weather","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]}' http://127.0.0.1:8008/v1/chat/completions | python3 -c 'import sys,json;d=json.load(sys.stdin);m=d["choices"][0]["message"];print(bool(m.get("tool_calls")))' 2>/dev/null)"
chk reasoning_9000 "True" "$(curl -s -m 120 -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{"model":"mel_llm","messages":[{"role":"user","content":"What is 17*23?"}],"max_tokens":300,"temperature":0,"reasoning_effort":"high"}' http://127.0.0.1:9000/v1/chat/completions | python3 -c 'import sys,json;d=json.load(sys.stdin);m=d["choices"][0]["message"];print(bool(m.get("reasoning_content") or m.get("reasoning")))' 2>/dev/null)"
python3 - <<'PY' > /tmp/s17_long_prompt.txt
print("The quick brown fox jumps over the lazy dog. " * 3400)
PY
chk long_context_9000 "200" "$(python3 - <<'PY'
import json,urllib.request
text=open('/tmp/s17_long_prompt.txt').read()
tok=[v['token'] for k,v in sorted(json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))['students'].items()) if isinstance(v,dict) and v.get('enabled') and not k.startswith('s16')][0]
body=json.dumps({"model":"mel_llm","messages":[{"role":"user","content":text+"\nFirst sentence?"}],"max_tokens":8,"temperature":0,"reasoning_effort":"none"}).encode()
r=urllib.request.Request("http://127.0.0.1:9000/v1/chat/completions",data=body,headers={"Content-Type":"application/json","Authorization":"Bearer "+tok})
print(urllib.request.urlopen(r,timeout=300).status)
PY
)"

echo "== security"
chk status_leak64 "0" "$(perl manage_lab_vllm_nginx_from_master_v022_qwen35b.pl status 2>&1 | grep -cE '[0-9a-f]{64}' || true)"
chk list_students_leak64 "0" "$(perl deploy_nginx_gateway_v022_qwen35b.pl list-students 2>&1 | grep -cE '[0-9a-f]{64}' || true)"
chk bifrost_admin_unauth "401" "$(code http://127.0.0.1:8081/api/governance/virtual-keys)"
chk gateway_metrics_unauth "401" "$(code http://127.0.0.1:9000/metrics)"
chk gateway_models_badauth "401" "$(code -H 'Authorization: Bearer ***' http://127.0.0.1:9000/v1/models)"
chk gate_loopback_only "1" "$(ss -ltn | awk '{print $4}' | grep -c '^127.0.0.1:8009$')"
chk bifrost_loopback_only "1" "$(ss -ltn | awk '{print $4}' | grep -c '^127.0.0.1:8081$')"
chk secrets_perms "600" "$(stat -c '%a' /local_opt/lab-vllm-gateway/config/students_tokens.json)"
chk bifrost_secrets_perms "600" "$(stat -c '%a' /etc/bifrost/secrets.env)"
chk repo_tokens "0" "$(grep -rIlE '[0-9a-f]{64}' /home/vLLM_installation_dgx_v22 --include='*.md' --include='*.sh' --include='*.pl' --include='*.json' 2>/dev/null | grep -vcE 'students_tokens|evidence/' || true)"
chk backup_checksums "OK" "$(cd /local_opt/vllm-backup-v5/20261225T223922 && sha256sum -c SHA256SUMS >/dev/null 2>&1 && echo OK || echo BAD)"
chk gate_state_clean "0" "$(curl -s -m 5 http://127.0.0.1:8009/_admission/state | python3 -c 'import sys,json;d=json.load(sys.stdin);print(int(d["running"]==0 and d["queued"]==0))')"

echo "== recovery"
PID0=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
ssh node13 'systemctl stop vllm-mel.service'
echo 0 > /var/lib/vllm_qwen35b_watchdog/fail_count
echo 0 > /var/lib/vllm_qwen35b_watchdog/last_restart_epoch
for n in 1 2 3; do bash /usr/local/sbin/vllm_qwen35b_watchdog.sh >/dev/null 2>&1; done
PID1=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
chk crash_recovery_active "active" "$(ssh node13 'systemctl is-active vllm-mel.service')"
chk crash_recovery_new_pid "True" "$([ -n "$PID1" ] && [ "$PID1" != "0" ] && echo True || echo False)"
chk contract_after_recovery "passed=11 failed=0" "$(contract http://127.0.0.1:9000)"
chk candidate_after_recovery "200" "$(code http://127.0.0.1:8008/healthz)"
systemctl restart bifrost.service; sleep 3
chk bifrost_restart_candidate "passed=11 failed=0" "$(contract http://127.0.0.1:8008)"
systemctl restart admission-gate.service; sleep 2
chk gate_restart_candidate "passed=11 failed=0" "$(contract http://127.0.0.1:8008)"
nginx -s reload; sleep 1
chk nginx_reload_contract "passed=11 failed=0" "$(contract http://127.0.0.1:9000)"

{ printf '{"ran_at":"%s","passed":%d,"failed":%d,"tests":[%s]}\n' "$(date --iso-8601=seconds)" "$pass" "$fail" "$(IFS=,; echo "${results[*]}")" > "$OUT"; }
echo "SUMMARY passed=$pass failed=$fail written=$OUT"
[ "$fail" -eq 0 ]
