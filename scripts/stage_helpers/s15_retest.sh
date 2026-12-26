#!/usr/bin/env bash
set -u
cd /home/vLLM_installation_dgx_v22
G="perl deploy_nginx_gateway_v022_qwen35b.pl"
for i in 1 2 3 4 5 6 7 8 9 10; do $G add-student --student-id=s15b$i --rpm-limit=600 --max-concurrent=4 >/dev/null 2>&1; done
sleep 3
python3 scripts/s15_burst_retest.py
for i in 1 2 3 4 5 6 7 8 9 10; do $G remove-student --student-id=s15b$i >/dev/null 2>&1; done
python3 -c "import json;print('students', len(json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))['students']))"
