#!/usr/bin/env bash
# S12 acceptance F: component failure detection + recovery (bifrost, admission gate, nginx)
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
for unit in bifrost.service admission-gate.service nginx.service; do
  echo "== stop $unit"
  systemctl stop "$unit"
  sleep 1
  echo "state after stop: $(systemctl is-active "$unit" 2>&1)"
  bash /usr/local/sbin/vllm_qwen35b_watchdog.sh >/dev/null 2>&1
  echo "after watchdog run: $(systemctl is-active "$unit" 2>&1)"
  grep -E "COMPONENTS|CLASSIFY (bifrost|gate|nginx)_unhealthy" $LOG | tail -2 | cut -c1-200
  sleep 1
done
echo "== final health"
echo "bifrost=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://127.0.0.1:8081/health) gate=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://127.0.0.1:8009/_admission/state) nginx9000=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://127.0.0.1:9000/healthz)"
tail -2 $LOG | cut -c1-200
