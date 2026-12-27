#!/usr/bin/env bash
# node13 helper: start a candidate vLLM (MTP spec-tokens N) on an isolated port with its own session/pgid.
# usage: cand_start.sh <spec_tokens> <port> <logfile> <pgidfile>
set -euo pipefail
SPEC="${1:?spec tokens}"; PORT="${2:?port}"; LOG="${3:-/tmp/cand.log}"; PF="${4:-/tmp/cand.pgid}"
source /local_opt/vllm-install-qwen38-v0271/.vllm/bin/activate
cd /local_opt/vllm-install-qwen38-v0271/vllm
export PYTHONPATH=/local_opt/vllm-install-qwen38-v0271/vllm:${PYTHONPATH:-}
export HF_HOME=/local_opt/hf-vllm/node13
export HUGGINGFACE_HUB_CACHE=/local_opt/hf-vllm/node13/hub
export VLLM_CACHE_ROOT=/local_opt/vllm-cache/node13/vllm
export TMPDIR=/local_opt/tmp-vllm/node13
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=8
export TRITON_PTXAS_PATH=/usr/local/cuda/bin/ptxas
export TORCH_CUDA_ARCH_LIST=12.1a
export HF_HUB_ENABLE_HF_TRANSFER=1
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_ENGINE_READY_TIMEOUT_S=1800
setsid bash -c "echo \$\$ > '$PF'; exec python -m vllm.entrypoints.openai.api_server \
  --model /local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8 \
  --served-model-name mel_llm \
  --host 0.0.0.0 --port '$PORT' \
  --tensor-parallel-size 1 --dtype auto \
  --gpu-memory-utilization 0.75 \
  --max-model-len 560000 \
  --max-num-batched-tokens 16384 \
  --max-num-seqs 10 \
  --kv-cache-dtype fp8 \
  --trust-remote-code --language-model-only \
  --enable-prefix-caching --enable-chunked-prefill \
  --moe-backend triton \
  --reasoning-parser qwen4 \
  --enable-auto-tool-choice --tool-call-parser qwen4 \
  --spec-method qwen4_exp_mtp --spec-tokens '$SPEC' \
  --uvicorn-log-level info" > "$LOG" 2>&1 < /dev/null &
sleep 2
echo "STARTED spec=$SPEC port=$PORT pgid=$(cat "$PF" 2>/dev/null)"
