# Candidate launch notes (isolated ports, FP8 only, same weights)
# DO NOT run on production port 8000. Stop/start only candidate services.

## A0 (control, production baseline) - already running
# node13:8000, alias mel_llm, see baseline_manifest.json

## A2 MTP candidate (isolated port 8011) - NOT RUN (single-GB10 blocker)
# Requires stopping prod or having free GPU memory (not available).
# Proposed args (delta from A0 only): --port 8011 --speculative-method qwen4_exp_mtp --num-speculative-tokens 1
# Validation before any promotion: contract, tool, thinking, math/code/science quality, TTFT, tok/s, 12h soak.

## A3 throughput-tuning candidate (isolated port 8012) - NOT RUN
# Delta idea: --max-num-seqs 12 (from 10) OR --max-num-batched-tokens 24576 (from 16384) - ONE change at a time.
# Must watch KV pressure / OOM.

## SGLang candidate (isolated port 30000) - NOT RUN
# Requires compatible image for GB10/CUDA13/aarch64 and stopping prod.
# docker run --gpus all --network host <pinned-image> python3 -m sglang.launch_server \
#   --model-path /local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8 --port 30000 --host 0.0.0.0 \
#   --served-model-name mel_llm --tp 1 --context-length 560000
# Then run contract/bench against :30000.
