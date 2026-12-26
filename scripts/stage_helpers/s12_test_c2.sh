#!/usr/bin/env bash
# S12 acceptance C2: crash -> detected -> forensics -> controlled recovery via watchdog (cooldown cleared for the test)
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
STATE=/var/lib/vllm_qwen35b_watchdog
echo 0 > "$STATE/last_restart_epoch"
echo 0 > "$STATE/fail_count"
echo "== stopping vllm-mel (simulated crash)"
ssh node13 'systemctl stop vllm-mel.service'
sleep 2
echo "state after stop: $(ssh node13 'systemctl is-active vllm-mel.service' 2>&1)"
for n in 1 2 3; do
  bash /usr/local/sbin/vllm_qwen35b_watchdog.sh > /tmp/wd2_run_$n.out 2>&1
  echo "== run $n rc=$? : $(tail -1 $LOG | cut -c1-200)"
done
echo "== after"
ssh node13 'systemctl is-active vllm-mel.service; systemctl show -p MainPID --value vllm-mel.service; uptime'
curl -s -m 10 -o /dev/null -w "candidate_health=%{http_code}\n" http://127.0.0.1:8008/healthz
echo "== last 6 log lines"
tail -6 $LOG | cut -c1-220
d=$(ls -td /var/lib/vllm_qwen35b_watchdog/forensics/*/ | head -1)
echo "latest forensics: $d node13_capture_bytes=$(wc -c < $d/node13_capture_path.log)"
