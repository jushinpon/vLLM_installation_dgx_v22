#!/usr/bin/env bash
# resilience_drill.sh - T5 control drills (run on master, low-traffic window).
#  1) normalizer restart (stream path component)
#  2) maintenance marker: watchdog skips while marked, resumes after removal
#  3) recovery drill: backend stopped with fail_count=2 -> watchdog restarts it;
#     during the outage a gateway chat call must return JSON 502.
set -u

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WD=/usr/local/sbin/vllm_qwen35b_watchdog.sh
LOG=/var/log/vllm_qwen35b_watchdog.log
STATE=/var/lib/vllm_qwen35b_watchdog

say() { echo; echo "==== $* ===="; }

say "1) normalizer restart"
systemctl restart mel-normalizer
sleep 1
echo "active=$(systemctl is-active mel-normalizer) health=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:8010/health)"

say "2) maintenance marker"
date +%s > "$STATE/maintenance"
"$WD" >/dev/null 2>&1 || true
tail -1 "$LOG" | cut -c1-120
rm -f "$STATE/maintenance"
"$WD" >/dev/null 2>&1 || true
tail -1 "$LOG" | cut -c1-120

say "3) recovery drill (fail_count=2, clean stop, watchdog restart)"
echo 2 > "$STATE/fail_count"
t0=$(date +%s)
ssh -n -o BatchMode=yes -o ConnectTimeout=10 node13 'systemctl stop vllm-mel.service'
sleep 1
echo "stopped; backend_direct_health=$(curl -s -o /dev/null -w '%{http_code}' -m 3 http://node13:8000/health)"
python3 "$REPO/scripts/gateway/test_error_responses.py" --skip-burst --expect-502 | tail -3
"$WD" >/dev/null 2>&1 &
wdp=$!
up=0
for i in $(seq 1 360); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 2 http://node13:8000/health || true)
  if [ "$code" = "200" ]; then up=1; echo "backend up after $(( $(date +%s) - t0 ))s"; break; fi
  sleep 1
done
wait "$wdp" 2>/dev/null || true
[ "$up" = "1" ] || echo "WARN backend not up within wait"
tail -5 "$LOG" | cut -c1-140
echo "fail_count=$(cat "$STATE/fail_count" 2>/dev/null)"
