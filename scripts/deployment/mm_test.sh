#!/usr/bin/env bash
set -u
M=/var/lib/vllm_qwen35b_watchdog/maintenance
date +%s > $M
ssh -n node13 "systemctl stop vllm-mel.service"
sleep 4
ssh -n node13 "setsid nohup bash /tmp/launch_mm_test.sh > /tmp/mm_test.log 2>&1 < /dev/null & sleep 1; echo started"
code=000
for i in $(seq 1 110); do
  date +%s > $M
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://node13:8011/v1/models 2>/dev/null || true)
  if [ "$code" = "200" ]; then break; fi
  if ! ssh -n -o BatchMode=yes node13 "pgrep -f 'api_server.*8011' >/dev/null"; then echo "PROC_DEAD at ${i}"; break; fi
  sleep 5
done
echo "MM code=$code waited=$((i*5))s"
ssh -n -o BatchMode=yes node13 "grep -aE 'MultiModal|multimodal|vision|Vision|ERROR|Traceback|Error|startup complete|Model loading took|KV cache size|mm_processor|processor' /tmp/mm_test.log | tail -25 | cut -c1-320"
