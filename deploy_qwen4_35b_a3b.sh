#!/usr/bin/env bash
# Deploy Qwen4-35B-A3B-FP8 (served as mel_llm) on cluster195 master + node13.
# Replaces the Qwen3.8-27B-NVFP4 + DFlash2 profile (2026-12-25 owner decision).
# vLLM v0.36.0 (minimum for Qwen4 per upstream recipe) is installed in the
# original runtime root /local_opt/vllm-install-qwen38-v0271.
set -euo pipefail

SETUP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_HOST="node13"
RUNTIME_ROOT="/local_opt/vllm-install-qwen38-v0271"
TARGET_MODEL="/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8"
# Tunables (S08 measured defaults)
MAX_MODEL_LEN="${MAX_MODEL_LEN:-320000}"
GPU_MEM_UTIL="${GPU_MEM_UTIL:-0.75}"
MAX_NUM_SEQS="${MAX_NUM_SEQS:-10}"
# A2 (2026-12-28): Qwen4 native MTP speculative decoding, validated 2h soak + contract
SPEC_METHOD="${SPEC_METHOD:-qwen4_exp_mtp}"
SPEC_TOKENS="${SPEC_TOKENS:-1}"

usage() {
  cat <<EOF
Usage: deploy_qwen4_35b_a3b.sh [--deploy|--watchdog|--all] [--backend-host HOST]

  --deploy     Restart backend with Qwen4-35B-A3B-FP8 profile (+ smoke test)
  --watchdog   Install watchdog with the Qwen4 restart profile
  --all        deploy then watchdog (default)
EOF
}

ACTION="all"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --deploy) ACTION="deploy"; shift ;;
    --watchdog) ACTION="watchdog"; shift ;;
    --all) ACTION="all"; shift ;;
    --backend-host) BACKEND_HOST="$2"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown: $1" >&2; exit 2 ;;
  esac
done

manager_common_args() {
  cat <<EOF
--backend-host=$BACKEND_HOST
--install-root=$RUNTIME_ROOT
--venv-root=$RUNTIME_ROOT/.vllm
--vllm-src-root=$RUNTIME_ROOT/vllm
--model-id=$TARGET_MODEL
--served-model-name=mel_llm
--gpu-memory-utilization=$GPU_MEM_UTIL
--max-model-len=$MAX_MODEL_LEN
--max-num-batched-tokens=16384
--max-num-seqs=$MAX_NUM_SEQS
--kv-cache-dtype=fp8
--tool-call-parser=qwen4
--reasoning-parser=qwen4
--default-chat-template-kwargs=
--limit-mm-per-prompt={"image":4}
--no-language-model-only
--speculative-method=$SPEC_METHOD
--speculative-model=
--num-speculative-tokens=$SPEC_TOKENS
--performance-mode=
--optimization-level=
EOF
}

deploy_backend() {
  echo "=== Deploying Qwen4-35B-A3B-FP8 backend profile ==="
  mapfile -t args < <(manager_common_args)
  perl "$SETUP_DIR/manage_lab_vllm_nginx_from_master_v022_qwen35b.pl" \
    backend-restart "${args[@]}" --smoke-test-after-start
}

install_watchdog() {
  echo "=== Installing Qwen4 watchdog profile ==="
  mapfile -t args < <(manager_common_args)
  perl "$SETUP_DIR/manage_lab_vllm_nginx_from_master_v022_qwen35b.pl" \
    install-watchdog "${args[@]}"
}

case "$ACTION" in
  deploy) deploy_backend ;;
  watchdog) install_watchdog ;;
  all) deploy_backend; install_watchdog ;;
esac
