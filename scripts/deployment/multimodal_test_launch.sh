#!/usr/bin/env bash
set -euo pipefail

source '/local_opt/vllm-install-qwen38-v0271/.vllm/bin/activate'
cd '/local_opt/vllm-install-qwen38-v0271/vllm'
export PYTHONPATH='/local_opt/vllm-install-qwen38-v0271/vllm':${PYTHONPATH:-}
export HF_HOME='/local_opt/hf-vllm/node13'
export HUGGINGFACE_HUB_CACHE='/local_opt/hf-vllm/node13/hub'
export VLLM_CACHE_ROOT='/local_opt/vllm-cache/node13/vllm'
export TMPDIR='/local_opt/tmp-vllm/node13'
export OMP_NUM_THREADS='8'
export MKL_NUM_THREADS='8'
export TRITON_PTXAS_PATH="/usr/local/cuda/bin/ptxas"
export TORCH_CUDA_ARCH_LIST="12.1a"
export HF_HUB_ENABLE_HF_TRANSFER="1"
export VLLM_WORKER_MULTIPROC_METHOD="spawn"
export VLLM_ENGINE_READY_TIMEOUT_S=1800

CMD=(
  python -m vllm.entrypoints.openai.api_server
  --model '/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8'
  --served-model-name 'mel_llm'
  --host '0.0.0.0'
  --port '8011'
  --tensor-parallel-size '1'
  --dtype 'auto'
  --gpu-memory-utilization '0.75'
  --max-model-len '320000'
  --max-num-batched-tokens '16384'
  --max-num-seqs '10'
  --uvicorn-log-level info
)
CMD+=(--kv-cache-dtype 'fp8')
CMD+=(--trust-remote-code)
CMD+=(--no-language-model-only)
CMD+=(--limit-mm-per-prompt '{"image":4}')
CMD+=(--enable-prefix-caching)
CMD+=(--enable-chunked-prefill)
CMD+=(--moe-backend triton)
CMD+=(--spec-method 'qwen4_exp_mtp')
CMD+=(--spec-tokens '1')
CMD+=(--reasoning-parser 'qwen4')
CMD+=(--enable-auto-tool-choice)
CMD+=(--tool-call-parser 'qwen4')

echo "Starting vLLM OpenAI-compatible server..."
printf 'Command: '
printf '%q ' "${CMD[@]}"
echo

exec "${CMD[@]}"
