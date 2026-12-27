#!/usr/bin/env bash
# node13 helper: stop any candidate vLLM (api_server with given port, else any api_server) and wait GPU free.
# usage: cand_stop.sh [port]
set -u
PORT="${1:-}"
PGID=""
if [ -n "$PORT" ]; then
  PGID=$(ps -eo pgid,cmd | grep '[o]penai.api_server' | grep -- "--port $PORT" | awk '{print $1}' | head -1)
else
  PGID=$(ps -eo pgid,cmd | grep '[o]penai.api_server' | awk '{print $1}' | head -1)
fi
if [ -n "$PGID" ]; then kill -TERM -"$PGID" 2>/dev/null || true; echo "signal TERM pgid=$PGID"; else echo "no api_server found"; fi
for i in $(seq 1 45); do
  apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ' | tr '\n' ',')
  if [ -z "$apps" ]; then echo "GPU_FREE after ${i}s"; exit 0; fi
  sleep 1
done
echo "FORCE_KILL remaining=$apps"
pkill -9 -f "vllm.entrypoints.openai.api_server" 2>/dev/null || true
pkill -9 -f "VLLM::EngineCore" 2>/dev/null || true
sleep 3
apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ' | tr '\n' ',')
if [ -z "$apps" ]; then echo "GPU_FREE_FORCE"; else echo "GPU_BUSY apps=$apps"; exit 1; fi
