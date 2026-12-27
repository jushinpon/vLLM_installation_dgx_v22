#!/usr/bin/env bash
set -u
M=/var/lib/vllm_qwen35b_watchdog/maintenance
date +%s > $M
( for i in $(seq 1 40); do date +%s > $M; sleep 30; done ) &
KM=$!
ssh -n -o BatchMode=yes node13 "systemctl restart vllm-mel.service"
code=000
for i in $(seq 1 120); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://node13:8000/v1/models || true)
  [ "$code" = "200" ] && break
  sleep 5
done
echo "READY code=$code waited=$((i*5))s"
sleep 4
ssh -n -o BatchMode=yes node13 "grep -E 'Model loading took|Available KV cache|GPU KV cache size|Application startup|speculative|Speculative|Qwen4ExpMTP' /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | tail -8"
GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh > /root/s2/contract_after_a2.txt 2>&1; echo "CONTRACT rc=$? $(tail -1 /root/s2/contract_after_a2.txt)"
python3 /root/s2/probes.py http://node13:8000 > /root/s2/probes_after_a2.json 2>&1; echo "PROBES $(tail -1 /root/s2/probes_after_a2.json)"
kill $KM 2>/dev/null
sleep 1
rm -f $M
echo DONE_A2_DEPLOY
