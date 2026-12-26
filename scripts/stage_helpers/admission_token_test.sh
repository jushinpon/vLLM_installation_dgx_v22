#!/usr/bin/env bash
set -u
bash /root/s11_gate_start.sh >/dev/null 2>&1
cd /local_opt/lab-vllm-gateway
nohup setsid python3 admission_gate.py --listen-port 8010 --token-budget 50000 > /tmp/gate8010.log 2>&1 < /dev/null &
echo $! > /tmp/gate8010.pid
sleep 2
python3 - <<'PYEOF'
import json,http.client
d=dict(l.strip().split("=",1) for l in open("/root/.bifrost_secrets") if "=" in l)
VK=d["BIFROST_INTERNAL_VK"]
body=json.dumps({"model":"mel_llm","messages":[{"role":"user","content":"hi"}],"max_tokens":60000,"temperature":0}).encode()
c=http.client.HTTPConnection("127.0.0.1",8010,timeout=30)
c.request("POST","/v1/chat/completions",body=body,headers={"Content-Type":"application/json","x-bf-vk":VK,"X-Student-ID":"tokbig"})
r=c.getresponse(); print("token_budget_reject", r.status, r.read()[:200])
PYEOF
kill "$(cat /tmp/gate8010.pid)" 2>/dev/null
echo "== 8009 state"; curl -s -m 5 http://127.0.0.1:8009/_admission/state; echo
