# Stage 1 — Stage Report (Research & Technical Feasibility)

**Gate: PASS** (2026-12-27T17:05:00+08:00)

## Delivered
- Verified sources (ego-lite browser): vLLM/SGLang releases+docs, NVIDIA DGX Spark vLLM/SGLang playbooks, NVIDIA forum, HF Qwen4-35B-A3B(-FP8) model cards, 5 community repos, Docker image, YouTube (mismatch). `reports/stage_01/verified_sources.json`
- Local verification: vLLM 0.36.1.dev0+g770a0d5ea supports `qwen4_exp_mtp`/`dflash` etc; model is `qwen4_moe` FP8 with 1565 MTP weight keys; GB10/CUDA 13.0/driver 580.159.03; production healthy.
- Outputs: `research_report.md`, `compatibility_matrix.md`, `risk_register.md`, `review_report.md`, gate decision, this report, raw logs.

## Key conclusions
- FP8 official model is the correct baseline (already deployed). 
- MTP feasible to test (weights present, vLLM method present) but unproven here — Stage 2 isolated A/B only.
- DFlash2/community kernels/NVFP4/TensorFold/MXFP8 are experimental/risky or constraint-violating for production; R3-R5 rules apply.
- SGLang has official cookbook/playbook but version/CUDA fit must be validated in isolated env (Stage 3).
- No production changes made.

## Next
Stage 2: vLLM FP8 optimization on isolated candidate port (same weights) — baseline metrics, then low-risk knobs, then MTP test; all with contract/quality/soak/rollback evidence.
