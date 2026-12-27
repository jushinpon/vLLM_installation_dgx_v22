# VERIFIED TECHNICAL REFERENCES

Verified 2026-12-27 via ego-lite browser (mel_ai Profile 5) + local checks. Raw captures: `reports/stage_01/raw_logs/`.

## Official
- vLLM releases: https://github.com/vllm-project/vllm/releases (Qwen4 MoE + DGX Spark recipes noted)
- vLLM docs: https://docs.vllm.ai/en/latest/ (FP8/MTP/DFlash/tool calling supported)
- vLLM supported models: https://docs.vllm.ai/en/latest/models/supported_models/
- SGLang releases: https://github.com/sgl-project/sglang/releases (Qwen4-35B-A3B card/cookbook; 1.0.1 cu134/torch2.15 note)
- SGLang docs: https://docs.sglang.io/
- NVIDIA DGX Spark SGLang playbook: https://build.nvidia.com/spark/sglang
- NVIDIA DGX Spark vLLM playbook: https://build.nvidia.com/spark/vllm
- NVIDIA DGX Spark forum: https://forums.developer.nvidia.com/c/accelerated-computing/dgx-spark-gb10/719
- HF model (official FP8): https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8 (Apache-2.0, FP8, MTP update 2026/12/07 note)
- HF base model: https://huggingface.co/Qwen/Qwen4-35B-A3B

## Community (verified reachable; not production-trusted)
- https://github.com/prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark (MIT, FP8 recipe)
- https://github.com/MiaAI-Lab/Qwen4-35B-FP8-DGX-Spark (Apache-2.0, custom sm_121 kernels, mixed lanes)
- https://github.com/tonyd2wild/Qwen4-35B-A3B-DGX-Spark (FP8 + later NVFP4/TensorFold/MXFP8)
- https://github.com/sunshinejnjn/qwen4-sm121a-native (NVFP4/plugin, R4)
- https://hub.docker.com/r/pilcothink/vllm_spark (provenance insufficient, R5)

## Mismatched / not evidence
- https://youtu.be/g8m6e0VrgLE — 4090D/5090D consumer GPU video, not DGX Spark GB10.

## Local evidence
- node13 vLLM 0.36.1.dev0+g770a0d5ea supports `qwen4_exp_mtp` (help). Model config qwen4_moe FP8, 1565 MTP weight keys.
- S0/S14 real measurements on production.
