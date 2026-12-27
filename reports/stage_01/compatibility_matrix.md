# Stage 1 — Compatibility Matrix (Qwen4-35B-A3B FP8 / DGX Spark GB10)

Legend: **SUPPORTED** = verified locally or by official docs + local fit; **LIKELY** = official/community signal but not validated on this node; **EXPERIMENTAL** = works in code/community but risky/unproven here; **UNSUPPORTED** = violates constraint or no evidence.

| Area | Option | Status | Evidence | Notes |
|---|---|---|---|---|
| Model weights | `Qwen/Qwen4-35B-A3B-FP8` (official, Apache-2.0) | SUPPORTED | SRC-14, LOC-02/04 | 33 safetensors, FP8 block quant, in production |
| Model weights | NVFP4 / INT4 / MXFP8 / weight-changing fast profiles | UNSUPPORTED (by constraint) | IDEAS non-negotiable | May be used only as research reference, never production |
| Hardware | NVIDIA DGX Spark GB10, 128GB unified, aarch64 | SUPPORTED | LOC-03/04 | driver 580.159.03, CUDA 13.0 |
| vLLM runtime | vLLM 0.36.0 line (current 0.36.1.dev0+g770a0d5ea) serving qwen4_moe | SUPPORTED | LOC-01/04, S0 PASS | production baseline |
| vLLM FP8 KV | `--kv-cache-dtype fp8` | SUPPORTED | launch args + S0 | already enabled |
| vLLM prefix cache | `--enable-prefix-caching` | SUPPORTED | launch args + S0 | already enabled |
| vLLM chunked prefill | `--enable-chunked-prefill` | SUPPORTED | launch args + S0 | already enabled |
| vLLM tool calling | `--enable-auto-tool-choice --tool-call-parser qwen4` | SUPPORTED | S0 AT07, contract | PASS |
| vLLM reasoning | `--reasoning-parser qwen4` | SUPPORTED | S0 AT07 | PASS |
| vLLM speculative | `--spec-method qwen4_exp_mtp` (MTP weights present in model) | LIKELY/EXPERIMENTAL | LOC-01/02, SRC-14 | Must A/B test in isolated port; quality+latency+stability gate required |
| vLLM speculative | `--spec-method dflash` / DFlash2 drafter | EXPERIMENTAL | LOC-01, SRC-01/10/09 | DFlash2 drafter/checkpoint for this exact FP8 model on GB10 is community-led; verify FP8-safe artifact |
| SGLang | SGLang 1.0.1+ with Qwen4-35B-A3B cookbook | LIKELY | SRC-03/04/05 | Official cookbook/card exists; CUDA/PyTorch version line must match node (SGLang 1.0.1 note: torch 2.15 cu134) |
| SGLang on GB10 | DGX Spark SGLang playbook | LIKELY | SRC-05 | Reachable; exact GB10/SM121 constraints need hands-on validation |
| Docker image | `pilcothink/vllm_spark` | UNSUPPORTED for prod | SRC-12 | provenance insufficient (R5) |
| Community kernels/patches | MiaAI-Lab sm_121 kernels / TensorFold / sunshine plugin | EXPERIMENTAL/UNSUPPORTED for prod now | SRC-09/10/11 | R3/R4; needs audit + correctness + rollback |
| YouTube benchmark | 4090D vs 5090D video | UNSUPPORTED (irrelevant) | SRC-13 | Not DGX Spark evidence |

## Decision for Stage 2
- Start with **vLLM-only**, FP8-only, no weight change, isolated candidate ports.
- Test order (low risk -> higher): measurement baseline -> batch/concurrency tuning (no behavior change) -> MTP (`qwen4_exp_mtp`) -> DFlash2 only if FP8-safe and justified.
- SGLang: Stage 3 isolated prototype only.
