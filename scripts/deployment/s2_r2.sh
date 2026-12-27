#!/usr/bin/env bash
# Second benchmark pass (repeat) for A0 / A3(MTP-2) / A2(MTP-1) to check variance, then restore production A0.
set -u
S=/root/s2
LOG=$S/r2.log
say(){ echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }
N13="ssh -o BatchMode=yes node13"

wait_ready(){ local port=$1 timeout=${2:-900} i=0
  while [ $i -lt $((timeout/5)) ]; do
    if curl -sf -m 5 "http://node13:$port/v1/models" >/dev/null 2>&1; then say "READY port=$port after $((i*5))s"; return 0; fi
    sleep 5; i=$((i+1)); done; say "NOT_READY port=$port"; return 1; }

bench(){ local label=$1 port=$2
  python3 $S/bench_candidate.py --host node13 --port $port --label "$label" --out $S/${label}_bench.jsonl --long >> $S/r2_bench.out 2>&1
  say "BENCH $label rc=$? $(python3 -c "import json;d=json.load(open('$S/${label}_bench_summary.json'));print(' | '.join('%s ok=%s agg=%s med=%s p95=%s'%(s.get('phase'),s.get('ok'),round(s.get('agg_tok_s') or 0,1),round(s.get('single_tok_s_median') or 0,1),round(s.get('ttft_p95') or 0,3)) for s in d['summaries']))" 2>/dev/null)"; }

# maintenance on (protect from watchdog while we juggle)
date +%s > /var/lib/vllm_qwen35b_watchdog/maintenance
setsid nohup bash -c 'for i in $(seq 1 60); do date +%s > /var/lib/vllm_qwen35b_watchdog/maintenance; sleep 120; done' > /dev/null 2>&1 &
say "== R2 start: A0 re-bench (running) =="
bench A0r2 8000

say "stopping A0 (systemd) -> A3 (MTP-2) re-bench"
$N13 "systemctl stop vllm-mel.service" 2>&1 | tee -a $LOG
$N13 "bash /tmp/cand_stop.sh" 2>&1 | tee -a $LOG
sleep 2
$N13 "bash /tmp/cand_start.sh 2 8011 /tmp/a3b.log /tmp/a3b.pgid" 2>&1 | tee -a $LOG
if wait_ready 8011 600; then bench A3r2 8011; fi
$N13 "bash /tmp/cand_stop.sh 8011" 2>&1 | tee -a $LOG
sleep 2

say "-> A2 (MTP-1) re-bench"
$N13 "bash /tmp/cand_start.sh 1 8011 /tmp/a2b.log /tmp/a2b.pgid" 2>&1 | tee -a $LOG
if wait_ready 8011 600; then bench A2r2 8011; fi
$N13 "bash /tmp/cand_stop.sh 8011" 2>&1 | tee -a $LOG
sleep 2

say "restoring production vllm-mel.service"
pkill -f 'seq 1 60' 2>/dev/null || true
rm -f /var/lib/vllm_qwen35b_watchdog/maintenance
$N13 "systemctl start vllm-mel.service" 2>&1 | tee -a $LOG
if wait_ready 8000 600; then
  GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh > $S/final_contract_r2.txt 2>&1
  say "FINAL_CONTRACT_R2 rc=$? $(tail -1 $S/final_contract_r2.txt)"
  python3 $S/probes.py http://node13:8000 > $S/FINAL_probes_r2.json 2>&1
  say "FINAL_PROBES_R2 $(tail -1 $S/FINAL_probes_r2.json)"
fi
date +%s > $S/R2DONE
say "== R2 DONE =="
