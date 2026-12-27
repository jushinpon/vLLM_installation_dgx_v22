# Stage 04 — Advanced FP8 Acceleration — stage_plan.md
Status: BLOCKED / PARTIALLY UNSUPPORTED
Date: 2026-12-27

## Findings
- DFlash2: vLLM exposes `dflash` spec method (LOC-01) but FP8-safe drafter/checkpoint for Qwen4-35B-A3B-FP8 on GB10 not officially verified; community recipes mix NVFP4/TensorFold/MXFP8 (constraint violation). => UNSUPPORTED for FP8-only production.
- MTP: feasible candidate (RSK-01/02) but runtime validation blocked by S2 blocker.
- Custom sm_121 kernels (MiaAI-Lab) / qwen4-sm121a-native plugin: R3/R4, not audited, NVFP4-focused or weight-touching risk => NOT eligible now.
- pilcothink docker image: R5 => REJECT.

## Gate
No PASS. Advanced candidates remain EXPERIMENTAL/UNSUPPORTED until FP8-safe artifacts + isolated validation + 24h soak.
