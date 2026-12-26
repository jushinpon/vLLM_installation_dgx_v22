#!/usr/bin/env bash
# S12 acceptance: (A) maintenance marker, (B) duplicate prevention via flock.
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
STATE=/var/lib/vllm_qwen35b_watchdog
echo "== before: $(wc -l < $LOG) lines"
echo "== A: maintenance marker"
touch "$STATE/maintenance"
bash /usr/local/sbin/vllm_qwen35b_watchdog.sh
tail -1 $LOG
rm -f "$STATE/maintenance"
echo "== B: duplicate prevention (hold flock, run watchdog)"
flock -n /run/vllm_qwen35b_watchdog.lock -c 'sleep 4' &
HOLDER=$!
sleep 1
before=$(wc -l < $LOG)
bash /usr/local/sbin/vllm_qwen35b_watchdog.sh
rc=$?
after=$(wc -l < $LOG)
echo "second_instance_rc=$rc log_lines_before=$before after=$after (no new line expected)"
wait $HOLDER 2>/dev/null
echo "== C: after releasing flock, normal run"
bash /usr/local/sbin/vllm_qwen35b_watchdog.sh
tail -2 $LOG
