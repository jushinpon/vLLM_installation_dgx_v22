#!/usr/bin/env bash
# S12 acceptance E: healthy-but-busy / long-context inference must NOT trigger a restart.
# Uses a copy of the watchdog with PROBE_TIMEOUT_SEC=2 to make the busy condition observable.
set -u
LOG=/var/log/vllm_qwen35b_watchdog.log
sed 's/^PROBE_TIMEOUT_SEC=240/PROBE_TIMEOUT_SEC=2/' /usr/local/sbin/vllm_qwen35b_watchdog.sh > /tmp/wd_probe2.sh
chmod +x /tmp/wd_probe2.sh
grep -n '^PROBE_TIMEOUT_SEC' /tmp/wd_probe2.sh

PID_BEFORE=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
echo "MainPID before: $PID_BEFORE"
echo 0 > /var/lib/vllm_qwen35b_watchdog/fail_count

# start a 340K-token long-context request on node13 in the background
ssh node13 'python3 - <<"PY" > /tmp/long_run.log 2>&1 &
import json, time, urllib.request
text = ("The quick brown fox jumps over the lazy dog. " * 34000)
body = json.dumps({"model": "mel_llm", "prompt": text, "max_tokens": 8, "temperature": 0}).encode()
t0 = time.time()
try:
    r = urllib.request.Request("http://127.0.0.1:8000/v1/completions", data=body, headers={"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=600))
    print("long request completed in", round(time.time()-t0,1), "s prompt_tokens", d["usage"]["prompt_tokens"])
except Exception as e:
    print("long request error", e)
PY'
sleep 4
echo "== running shortened-probe watchdog while long context is in flight"
bash /tmp/wd_probe2.sh >/dev/null 2>&1
tail -3 $LOG | cut -c1-260
PID_AFTER=$(ssh node13 'systemctl show -p MainPID --value vllm-mel.service')
echo "MainPID after: $PID_AFTER (unchanged=$([ "$PID_BEFORE" = "$PID_AFTER" ] && echo yes || echo no))"
echo "service state: $(ssh node13 'systemctl is-active vllm-mel.service')"
echo "fail_count: $(cat /var/lib/vllm_qwen35b_watchdog/fail_count)"
sleep 70
echo "== long request result:"; ssh node13 'cat /tmp/long_run.log'
echo "== normal watchdog probe after the long request:"
bash /usr/local/sbin/vllm_qwen35b_watchdog.sh >/dev/null 2>&1
tail -1 $LOG | cut -c1-200
