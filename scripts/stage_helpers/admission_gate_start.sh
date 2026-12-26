#!/usr/bin/env bash
set -u
PIDFILE=/local_opt/lab-vllm-gateway/admission_gate.pid
if [ -f "$PIDFILE" ]; then kill "$(cat $PIDFILE)" 2>/dev/null; sleep 1; fi
pgrep -f "python3 admission_gate.py" | while read p; do kill "$p" 2>/dev/null; done
sleep 1
cd /local_opt/lab-vllm-gateway
nohup setsid python3 admission_gate.py --listen-port 8009 --backend-port 8081 \
  > /local_opt/lab-vllm-gateway/admission_gate.log 2>&1 < /dev/null &
echo $! > "$PIDFILE"
sleep 2
curl -s -m 5 http://127.0.0.1:8009/_admission/state; echo
tail -2 /local_opt/lab-vllm-gateway/admission_gate.log
