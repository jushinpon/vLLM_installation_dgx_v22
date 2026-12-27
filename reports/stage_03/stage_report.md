# Stage 3 — SGLang FP8 Prototype (report)
Status: BLOCKED (runtime) / PREP COMPLETE.

## Why
Single GB10 running prod vLLM uses 93Gi/121Gi; SGLang load would require maintenance window. SGLang 1.0.1 notes torch 2.15/cu134; node CUDA 13.0 (compat to validate).

## Prep
- Official SGLang Qwen4 cookbook/card and NVIDIA DGX Spark SGLang playbook verified (SRC-03/04/05).
- Prototype command drafted (`configs/sglang_fp8/PROTOTYPE.md`) with pinned-image placeholder, isolated port 30000, FP8 same weights, mel_llm alias.

## Result
UNSUPPORTED at runtime in this window (no safe slot). No production change.
