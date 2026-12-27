# SGLang FP8 prototype (NOT RUN - blocked)

Blocked by: single GB10 running production vLLM (93Gi used / 27Gi avail). Loading SGLang would require maintenance window.
Version risk: SGLang 1.0.1 release note cites torch 2.15/cu134; node is CUDA 13.0 driver 580.159.03.

## Proposed isolated command (for maintenance window only)
```bash
# on node13, after stopping vllm-mel.service (maintenance window) OR on free hardware
docker run --rm --gpus all --network host \
  -v /local_opt/vllm-models:/models:ro \
  lmsysorg/sglang:<PINNED_DIGEST_FOR_GB10> \
  python3 -m sglang.launch_server \
    --model-path /models/Qwen-Qwen4-35B-A3B-FP8 \
    --served-model-name mel_llm \
    --host 0.0.0.0 --port 30000 \
    --tp 1 --context-length 262144 \
    --reasoning-parser qwen3-thinking  # verify actual parser name for Qwen4 in chosen version
```

## Acceptance (when runnable)
- /v1/models returns mel_llm
- contract 11/11 equivalent (auth, chat, stream, tool, reasoning)
- no OOM/crash in 12h soak
- quality non-inferior to A0
- rollback = stop container, start vllm-mel.service
