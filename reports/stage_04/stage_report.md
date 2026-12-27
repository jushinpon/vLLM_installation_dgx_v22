# Stage 4 — Advanced FP8 Acceleration (report)
Status: UNSUPPORTED / BLOCKED.

## Disposition
| Candidate | Class | Decision | Reason |
|---|---:|---|---|
| DFlash2 (Qwen4-35B-A3B FP8, GB10) | R3 | UNSUPPORTED | No FP8-safe, officially verified drafter/recipe for this exact model+HW; community mixes NVFP4/MXFP8/TensorFold weight changes. |
| MTP qwen4_exp_mtp | R2 | BLOCKED (runtime) | Feasible per model/vLLM; needs isolated A/B + soak (blocked by S2). |
| MiaAI-Lab sm_121 kernels | R3/R4 | REJECTED for now | Custom kernels; not audited; includes non-official weight lane. |
| sunshinejnjn plugin | R4 | UNSUPPORTED | NVFP4-focused / patching. |
| pilcothink docker image | R5 | REJECTED | Unverifiable provenance. |

No advanced candidate promoted.
