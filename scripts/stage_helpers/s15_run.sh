#!/usr/bin/env bash
set -u
cd /home/vLLM_installation_dgx_v22
G="perl deploy_nginx_gateway_v022_qwen35b.pl"
for i in 1 2 3 4 5 6 7 8 9 10; do
  $G add-student --student-id=s15c$i --rpm-limit=600 --max-concurrent=4 >/dev/null 2>&1
done
python3 - <<'PY' > /tmp/s15_before.json
import json
d=json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))
print(json.dumps({k:{kk:v.get(kk) for kk in ('allow_ip','rpm_limit','max_concurrent','enabled','token')} for k,v in d['students'].items() if not k.startswith('s15c')}, sort_keys=True))
PY
PID0=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
W0=$(wc -l < /var/log/vllm_qwen35b_watchdog.log)
OOM0=$(ssh node13 "tr '\r' '\n' < /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | grep -acE 'out of memory|OutOfMemory' || true")
echo "before: vllm_pid=$PID0 watchdog_lines=$W0 vllm_oom_lines=$OOM0"
rm -f /root/s15_results.jsonl /root/s15_summary.json
python3 scripts/s15_stress.py
echo "STRESS_RC=$?"
for i in 1 2 3 4 5 6 7 8 9 10; do
  $G remove-student --student-id=s15c$i >/dev/null 2>&1
done
python3 - <<'PY' > /tmp/s15_after.json
import json
d=json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))
print(json.dumps({k:{kk:v.get(kk) for kk in ('allow_ip','rpm_limit','max_concurrent','enabled','token')} for k,v in d['students'].items() if not k.startswith('s15c')}, sort_keys=True))
PY
PID1=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
W1=$(wc -l < /var/log/vllm_qwen35b_watchdog.log)
OOM1=$(ssh node13 "tr '\r' '\n' < /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | grep -acE 'out of memory|OutOfMemory' || true")
echo "after: vllm_pid=$PID1 (unchanged=$([ "$PID0" = "$PID1" ] && echo yes || echo NO)) vllm_oom_lines=$OOM1"
echo "watchdog window lines:"; sed -n "$((W0+1)),\$p" /var/log/vllm_qwen35b_watchdog.log | cut -c1-200
echo "restarts_in_window=$(sed -n "$((W0+1)),\$p" /var/log/vllm_qwen35b_watchdog.log | grep -c 'RESTART_BEGIN' || true)"
echo "watchdog_fail_lines=$(sed -n "$((W0+1)),\$p" /var/log/vllm_qwen35b_watchdog.log | grep -c 'PROBE_FAIL' || true)"
if cmp -s /tmp/s15_before.json /tmp/s15_after.json; then echo "existing_students_permissions_unchanged=yes"; else echo "existing_students_permissions_unchanged=NO"; fi
python3 -c "import json;d=json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'));print('students_after_cleanup', len(d['students']))"
echo "kernel_oom=$(ssh node13 "dmesg -T 2>/dev/null | grep -icE 'oom-kill|Killed process' || true")"
