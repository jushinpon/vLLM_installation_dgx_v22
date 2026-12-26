#!/usr/bin/env bash
# S12 acceptance D: restart limits / cooldown prevents immediate restart loop.
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
echo 0 > /var/lib/vllm_qwen35b_watchdog/fail_count
ssh node13 'systemctl stop vllm-mel.service'
sleep 2
for n in 1 2 3; do
  bash /usr/local/sbin/vllm_qwen35b_watchdog.sh >/dev/null 2>&1
  echo "run $n: $(tail -1 $LOG | cut -c1-160)"
done
echo "== expect RESTART_SKIPPED cooldown_active (last restart was minutes ago)"
echo "vllm state: $(ssh node13 'systemctl is-active vllm-mel.service' 2>&1)"
