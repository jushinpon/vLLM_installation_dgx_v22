# Stage 03 — Stable SGLang FP8 Prototype — stage_plan.md
Status: BLOCKED (runtime)
Date: 2026-12-27

## Blocker
Same single-GB10 constraint as S2 (27Gi available, prod uses 93Gi). SGLang container/model load would require stopping production vLLM.
SGLang 1.0.1 release notes indicate torch 2.15/cu134 stack; node runs CUDA 13.0 driver 580.159.03 — compatibility must be validated in isolated env.

## Prep completed
- Official sources verified (SGLang docs/cookbook, NVIDIA DGX Spark SGLang playbook).
- Prototype config drafted (isolated port 30000, FP8 model path, OpenAI-compatible API).
- Risk: RSK-05/06/11.

## Gate
Cannot PASS without live SGLang on DGX Spark + contract-compat + tool/thinking + 12h soak.
