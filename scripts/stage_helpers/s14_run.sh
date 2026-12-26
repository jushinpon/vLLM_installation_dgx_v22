#!/usr/bin/env bash
set -u
cd /home/vLLM_installation_dgx_v22
G="perl deploy_nginx_gateway_v022_qwen35b.pl"
for i in 1 2 3 4 5 6 7 8 9 10; do
  $G add-student --student-id=s14c$i --rpm-limit=600 --max-concurrent=6 >/dev/null 2>&1
done
echo "synthetic students: $(python3 -c "import json;print(sum(1 for k in json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))['students'] if k.startswith('s14c')))")"
rm -f /root/s14_results.jsonl
python3 scripts/s14_benchmark.py all 2>&1 | grep -E "^== phase|phase\"|success_rate|aggregate_out|per_user_out|ttft_p|itl_p|total_p|prompt_tok_s|mem_available|kv_cache|ok\"|prompt_tokens|long_context" | head -80
for i in 1 2 3 4 5 6 7 8 9 10; do $G remove-student --student-id=s14c$i >/dev/null 2>&1; done
echo "students after cleanup: $(python3 -c "import json;print(len(json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))['students']))")"
