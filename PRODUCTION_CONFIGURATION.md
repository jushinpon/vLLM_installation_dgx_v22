# PRODUCTION CONFIGURATION (Golden Baseline, retained)

## Endpoint / identity (immutable)
- Public URL: `http://<master>:9000/v1` (nginx)
- Model alias: `mel_llm` (max_model_len 560000)
- Auth: per-student tokens in `/local_opt/lab-vllm-gateway/config/students_tokens.json` (unchanged)
- Permissions: unchanged (`permission.json` / gateway config)

## Backend
- Host: node13 (DGX Spark GB10, aarch64, Ubuntu 24.04.4, driver 580.159.03, CUDA 13.0)
- Service: `vllm-mel.service` (enabled, Restart=no)
- Listen: 0.0.0.0:8000
- Model: `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8` (FP8, 33 safetensors, 58.7 GiB)

## vLLM launch (key args)
- vllm 0.36.1.dev0+g770a0d5ea (v0.36.0 line), torch 2.14.0+cu130
- --dtype auto --tensor-parallel-size 1 --gpu-memory-utilization 0.75
- --max-model-len 560000 --max-num-batched-tokens 16384 --max-num-seqs 10
- --kv-cache-dtype fp8 --enable-prefix-caching --enable-chunked-prefill
- --reasoning-parser qwen4 --enable-auto-tool-choice --tool-call-parser qwen4
- --language-model-only --moe-backend triton
- no speculative decoding

## Gateway / supervision
- master nginx :9000 -> node13:8000
- watchdog: `/usr/local/sbin/vllm_qwen35b_watchdog.sh` via `/etc/cron.d/vllm_qwen35b_watchdog` (every 2 min), PROBE_OK
- candidate (not production): :8008 -> :8009 gate -> :8081 bifrost -> node13:8000

## Backups
- `/local_opt/vllm-backup-v5/20261225T223922` (SHA256 verified)
- `/local_opt/vllm-backup-v5/golden_baseline_20261227T163413` (SHA256 verified)

## Change control
- No model/engine/weight/URL/key/alias/permission change without S6 hard gates + 72h soak + rollback drill.
