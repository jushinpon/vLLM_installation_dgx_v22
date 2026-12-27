#!/usr/bin/env bash
# Master-side sweep orchestrator (sequential on single GB10):
#   wait A2 soak end -> stop A2 -> A0 baseline (systemd vllm-mel) probes+bench
#   -> stop A0 -> A3 (MTP spec-tokens=2) probes+bench+2h soak
#   -> stop A3 -> A4 (MTP spec-tokens=3) probes+bench+2h soak
#   -> stop A4 -> restore production vllm-mel (A0) + contract check + remove maintenance marker
set -u
S=/root/s2
LOG=$S/sweep.log
say(){ echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }
N13="ssh -o BatchMode=yes node13"

wait_ready(){ # port timeout_s
  local port=$1 timeout=${2:-900} i=0
  while [ $i -lt $((timeout/5)) ]; do
    if curl -sf -m 5 "http://node13:$port/v1/models" >/dev/null 2>&1; then say "READY port=$port after $((i*5))s"; return 0; fi
    sleep 5; i=$((i+1))
  done
  say "NOT_READY port=$port timeout=$timeout"; return 1
}

wait_soak(){ # summary_file timeout_s
  local f=$1 timeout=${2:-9000} i=0
  while [ $i -lt $((timeout/15)) ]; do
    if [ -f "$f" ]; then say "SOAK_DONE $(basename "$f")"; return 0; fi
    sleep 15; i=$((i+1))
  done
  say "SOAK_TIMEOUT $f"; return 1
}

probe_and_bench(){ # label port
  local label=$1 port=$2
  python3 $S/probes.py "http://node13:$port" > $S/${label}_probes.json 2>&1
  say "PROBES $label rc=$? $(tail -1 $S/${label}_probes.json)"
  python3 $S/bench_candidate.py --host node13 --port $port --label $label --out $S/${label}_bench.jsonl --long >> $S/sweep_bench.out 2>&1
  say "BENCH $label rc=$? $(python3 -c "import json;d=json.load(open('$S/${label}_bench_summary.json'));print(' | '.join('%s ok=%s agg=%s p95=%s'%(s.get('phase'),s.get('ok'),round(s.get('agg_tok_s') or 0,1),round(s.get('ttft_p95') or 0,3)) for s in d['summaries']))" 2>/dev/null)"
}

start_soak(){ # label port
  local label=$1 port=$2
  nohup python3 $S/soak_candidate.py --base "http://node13:$port" --out $S/${label}_soak.jsonl --duration-h 2.0 --interval 60 > $S/${label}_soak.log 2>&1 &
  say "SOAK_STARTED $label pid=$!"
}

say "=== sweep start; waiting A2 soak (ends ~20:17) ==="
wait_soak $S/A2_soak_summary.json 9000
say "A2 soak summary: $(cat $S/A2_soak_summary.json 2>/dev/null | tr -d '\n')"

say "stopping A2 candidate"
$N13 "bash /tmp/cand_stop.sh 8011" 2>&1 | tee -a $LOG
sleep 2

say "starting vllm-mel.service (A0 baseline)"
$N13 "systemctl start vllm-mel.service" 2>&1 | tee -a $LOG
if wait_ready 8000 900; then probe_and_bench A0 8000; fi
$N13 "systemctl stop vllm-mel.service" 2>&1 | tee -a $LOG
$N13 "bash /tmp/cand_stop.sh" 2>&1 | tee -a $LOG
sleep 2

say "starting A3 (MTP spec-tokens=2) on 8011"
$N13 "bash /tmp/cand_start.sh 2 8011 /tmp/a3.log /tmp/a3.pgid" 2>&1 | tee -a $LOG
if wait_ready 8011 1200; then
  probe_and_bench A3 8011
  start_soak A3 8011
  wait_soak $S/A3_soak_summary.json 9000
  say "A3 soak summary: $(cat $S/A3_soak_summary.json 2>/dev/null | tr -d '\n')"
fi
$N13 "bash /tmp/cand_stop.sh 8011" 2>&1 | tee -a $LOG
sleep 2

say "starting A4 (MTP spec-tokens=3) on 8011"
$N13 "bash /tmp/cand_start.sh 3 8011 /tmp/a4.log /tmp/a4.pgid" 2>&1 | tee -a $LOG
if wait_ready 8011 1200; then
  probe_and_bench A4 8011
  start_soak A4 8011
  wait_soak $S/A4_soak_summary.json 9000
  say "A4 soak summary: $(cat $S/A4_soak_summary.json 2>/dev/null | tr -d '\n')"
fi
$N13 "bash /tmp/cand_stop.sh 8011" 2>&1 | tee -a $LOG
sleep 2

say "stopping keep_maint loop; restoring production vllm-mel.service"
pkill -f keep_maint.sh 2>/dev/null || true
rm -f /var/lib/vllm_qwen35b_watchdog/maintenance
$N13 "systemctl start vllm-mel.service" 2>&1 | tee -a $LOG
if wait_ready 8000 900; then
  GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh > $S/final_contract.txt 2>&1
  say "FINAL_CONTRACT rc=$? $(tail -1 $S/final_contract.txt)"
  python3 $S/probes.py http://node13:8000 > $S/FINAL_probes.json 2>&1
  say "FINAL_PROBES $(tail -1 $S/FINAL_probes.json)"
fi
date +%s > $S/DONE
say "=== SWEEP DONE ==="
