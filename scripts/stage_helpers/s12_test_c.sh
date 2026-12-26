#!/usr/bin/env bash
# S12 acceptance C: vLLM crash detected -> forensics captured -> controlled recovery.
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
echo "== stopping vllm-mel (simulated crash)"
ssh node13 'systemctl stop vllm-mel.service'
sleep 2
ssh node13 'systemctl is-active vllm-mel.service' || true
for n in 1 2 3; do
  echo "== watchdog run $n (fail_count before: $(cat /var/lib/vllm_qwen35b_watchdog/fail_count 2>/dev/null))"
  bash /usr/local/sbin/vllm_qwen35b_watchdog.sh > /tmp/wd_run_$n.out 2>&1
  echo "run $n rc=$?"
  tail -3 $LOG | cut -c1-220
  [ "$n" -lt 3 ] && sleep 2
done
echo "== after recovery"
ssh node13 'systemctl is-active vllm-mel.service; systemctl show -p MainPID --value vllm-mel.service'
curl -s -m 10 -o /dev/null -w "gateway_health=%{http_code}\n" http://127.0.0.1:9000/healthz
echo "== last watchdog lines"
tail -8 $LOG | cut -c1-220
echo "== latest forensics dir content"
d=$(ls -td /var/lib/vllm_qwen35b_watchdog/forensics/*/ | head -1)
echo "$d"
ls -la "$d" | head -8
wc -c "$d/node13_capture_path.log"; cat "$d/node13_capture_path.log" | head -3
