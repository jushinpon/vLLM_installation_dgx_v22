#!/usr/bin/env bash
# run_release_gates.sh - AGENTS.md "Definition of stable" gates G1..G8.
# Run on the master (cluster195) from the repo checkout:
#   bash scripts/gateway/run_release_gates.sh
# Exit 0 only when every gate passes. Prints one PASS/FAIL line per gate.
set -u

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_DIR"

PASS=0
FAIL=0

record() { # name ok(0/1) detail
  if [ "$2" = "0" ]; then PASS=$((PASS + 1)); printf 'PASS %-3s %s\n' "$1" "$3";
  else FAIL=$((FAIL + 1)); printf 'FAIL %-3s %s\n' "$1" "$3"; fi
}

# ---------- G1 API contract ----------
if [ -f tests/api_contract_check.sh ]; then
  G1=$(bash tests/api_contract_check.sh 2>&1 | tail -1)
elif [ -f /root/api_contract_check.sh ]; then
  G1=$(bash /root/api_contract_check.sh 2>&1 | tail -1)
else
  G1="contract script not found"
fi
case "$G1" in *"passed=11 failed=0"*) record G1 0 "$G1";; *) record G1 1 "$G1";; esac

# ---------- G2 reasoning compatibility matrix ----------
if [ -f scripts/gateway/test_reasoning_normalizer.py ]; then
  G2=$(python3 scripts/gateway/test_reasoning_normalizer.py 2>&1 | tail -1)
else
  G2="test_reasoning_normalizer.py missing"
fi
case "$G2" in *"RESULT: PASS"*) record G2 0 "$G2";; *) record G2 1 "$G2";; esac

# ---------- G3 image limit ----------
if [ -f scripts/deployment/mm_images_check.py ]; then
  G3OUT=$(python3 scripts/deployment/mm_images_check.py 2>&1 || true)
  G3=$(echo "$G3OUT" | grep -c -- '-> 200' || true)
  G3b=$(echo "$G3OUT" | tail -1)
  if [ "$G3" -ge 4 ] && echo "$G3b" | grep -q "images=5 -> 200"; then record G3 0 "200-responses=$G3; last: $G3b";
  else record G3 1 "200-responses=$G3; last: $G3b"; fi
else
  record G3 1 "mm_images_check.py missing"
fi

# ---------- G4 correctness probes ----------
G4=$(python3 scripts/benchmark/probes.py http://node13:8000 2>&1 | tail -1)
case "$G4" in *"PROBES PASS"*) record G4 0 "$G4";; *) record G4 1 "$G4";; esac

# ---------- G5 watchdog + backend service ----------
G5a=$(tail -3 /var/log/vllm_qwen35b_watchdog.log 2>/dev/null | grep -c 'PROBE_OK' || true)
G5b=$(ssh -n -o BatchMode=yes -o ConnectTimeout=10 node13 systemctl is-active vllm-mel.service 2>/dev/null || true)
if [ "$G5a" -ge 1 ] && [ "$G5b" = "active" ]; then record G5 0 "watchdog PROBE_OK in last 3 lines; vllm-mel active";
else record G5 1 "watchdog_ok_lines=$G5a; vllm-mel=$G5b"; fi

# ---------- G6 gateway components and upstream ----------
G6a=$(systemctl is-active mel-normalizer 2>/dev/null || true)
G6b=$(systemctl is-active nginx 2>/dev/null || true)
G6c=$(grep -c 'proxy_pass http://127.0.0.1:8010' /etc/nginx/conf.d/vllm-gateway.conf 2>/dev/null || true)
G6d=$(nginx -t 2>&1 | tail -1)
if [ "$G6a" = "active" ] && [ "$G6b" = "active" ] && [ "$G6c" -ge 1 ] && echo "$G6d" | grep -q 'test is successful'; then
  record G6 0 "mel-normalizer=$G6a nginx=$G6b upstream_8010_hits=$G6c nginx_t=ok"
else
  record G6 1 "mel-normalizer=$G6a nginx=$G6b upstream_8010_hits=$G6c nginx_t=$G6d"
fi

# ---------- G7 no silent outage ----------
# Count 502s AFTER the last watchdog PROBE_OK (i.e. after the backend was last
# seen healthy through nginx). 502s during a planned restart window are
# expected downtime and reported separately by the caller; the gate fails only
# when 502s continue after the service is back.
G7a=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://127.0.0.1:9000/healthz || true)
G7t=$(grep 'PROBE_OK' /var/log/vllm_qwen35b_watchdog.log 2>/dev/null | tail -1 | sed -E 's/^\[([0-9-]+) ([0-9:]+) CST\].*/\1T\2/')
G7b=0
if [ -n "$G7t" ] && [ -f /var/log/nginx/vllm-gateway-access.log ]; then
  G7b=$(awk -v t="$G7t" 'index($0,"time=")==1 && substr($0,6,19)>=t && index($0,"status=502") { n++ } END { print n + 0 }' /var/log/nginx/vllm-gateway-access.log)
fi
if [ "$G7a" = "200" ] && [ "$G7b" = "0" ] && [ -n "$G7t" ]; then record G7 0 "healthz=$G7a 502_since_last_PROBE_OK($G7t)=$G7b";
else record G7 1 "healthz=$G7a since=$G7t 502=$G7b"; fi

# ---------- G8 runtime matches intent ----------
G8=$(ssh -n -o BatchMode=yes -o ConnectTimeout=10 node13 '
  tr "\0" " " < /proc/$(pgrep -f vllm.entrypoints.openai.api_server | head -1)/cmdline |
  tr " " "\n" | grep -E -A1 "^(--spec-method|--spec-tokens|--limit-mm-per-prompt|--max-model-len)$" | tr "\n" " "')
G8log=$(ssh -n -o BatchMode=yes -o ConnectTimeout=10 node13 '
  grep -a "GPU KV cache size" /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | tail -1 | cut -c1-140')
ok8=1
echo "$G8" | grep -q 'qwen4_exp_mtp' || ok8=0
echo "$G8" | grep -q 'image' || ok8=0
echo "$G8log" | grep -q '2,2[0-9][0-9],[0-9][0-9][0-9] tokens' || ok8=0
if [ "$ok8" = "1" ]; then record G8 0 "cmdline=[$G8] kv=[$G8log]";
else record G8 1 "cmdline=[$G8] kv=[$G8log]"; fi

# ---------- G9 client parameter compatibility ----------
if [ -f scripts/gateway/test_client_compat.py ]; then
  G9=$(python3 scripts/gateway/test_client_compat.py 2>&1 | tail -1)
else
  G9="test_client_compat.py missing"
fi
case "$G9" in *"RESULT: PASS"*) record G9 0 "$G9";; *) record G9 1 "$G9";; esac

# ---------- G10 gateway error bodies are JSON (401/413; 429 burst is in extended tests) ----------
if [ -f scripts/gateway/test_error_responses.py ]; then
  G10=$(python3 scripts/gateway/test_error_responses.py --skip-burst 2>&1 | tail -1)
else
  G10="test_error_responses.py missing"
fi
case "$G10" in *"RESULT: PASS"*) record G10 0 "$G10";; *) record G10 1 "$G10";; esac

echo "---------------------------------------------"
echo "GATES: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" = "0" ]
