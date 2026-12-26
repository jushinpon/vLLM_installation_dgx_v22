#!/usr/bin/env python3
"""S14 correctness probes + OOM scan + KV metric names (run on master)."""
import json, subprocess, time, http.client, re

TOK = None
for line in open('/root/.bifrost_secrets'):
    pass
d = json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))
for k, v in sorted(d['students'].items()):
    if isinstance(v, dict) and v.get('enabled') and v.get('token'):
        TOK = v['token']; break

CASES = [
    ("17*23", "What is 17*23? Reply with just the number.", "391"),
    ("capital", "What is the capital of France? Reply with one word.", "paris"),
    ("code", "Write a Python function sum_sq(n) that returns the sum of squares 1..n. Only code, no markdown.", "def sum_sq"),
    ("science", "In one sentence, what does the Second Law of Thermodynamics say about entropy in an isolated system?", "entropy"),
]
out = []
for name, prompt, needle in CASES:
    body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 200, "temperature": 0, "reasoning_effort": "none"}).encode()
    c = http.client.HTTPConnection("127.0.0.1", 9000, timeout=120)
    c.request("POST", "/v1/chat/completions", body=body,
              headers={"Content-Type": "application/json", "Authorization": "Bearer " + TOK})
    r = c.getresponse()
    data = json.loads(r.read().decode())
    c.close()
    content = (data["choices"][0]["message"].get("content") or "")
    ok = needle.lower() in content.lower()
    out.append({"case": name, "http": r.status, "ok": ok, "excerpt": content[:120]})
    print(name, r.status, ok, repr(content[:80]))

print(json.dumps(out, indent=1))
open('/root/s14_correctness.json', 'w').write(json.dumps({"cases": out}, indent=1))

# OOM scan on node13 (vllm log since last start + dmesg) + kv metric names
ssh = subprocess.run(["ssh", "node13",
    "tr '\\r' '\\n' < /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | grep -acE 'out of memory|OutOfMemory|CUDA error: out of memory' || true; "
    "dmesg -T 2>/dev/null | grep -icE 'oom-kill|Killed process' || true; "
    "journalctl -k --since '-12 hours' --no-pager 2>/dev/null | grep -icE 'oom-kill|Killed process' || true; "
    "curl -s -m 5 http://127.0.0.1:8000/metrics | grep -iE 'kv_cache|gpu_cache|num_requests' | cut -d'{' -f1 | sort -u | head -10"],
    stdout=subprocess.PIPE).stdout.decode()
print("== node13 oom/kv scan ==")
print(ssh)
