# Stage 1 — Risk Register (S1-AT08)

**Date:** 2026-12-27
**Scope:** risks of adopting third-party patches / custom kernels / alternate engines for Qwen4-35B-A3B FP8 on DGX Spark.
**Risk classes (IDEAS.md Stage 4):** R1 low · R2 low-medium · R3 medium (code review + source verification + quality regression + independent test) · R4 high (same, heavier) · R5 prohibited in production.

| ID | Risk | Source | Class | Likelihood | Impact | Mitigation / decision | Owner |
|---|---|---|---|---|---|---|---|
| R-01 | Custom CUDA kernels (TensorFold/flashnext) break on driver/CUDA update or silently change numerics | MiaAI-Lab, tonyd2wild | R4 | Medium | High | Isolate in candidate env; source verification; numeric/quality regression; no production without independent soak; keep stock FP8 as control | S4 |
| R-02 | MXFP8 lm_head / hyper-connection patch (mxfp8-head-hc.diff, 188 lines/6 Zig files) changes output distribution or crashes | tonyd2wild | R4 | Low-Med | High | Code review + diff audit; verify output equivalence vs stock; independent test; treat as experiment only | S4 |
| R-03 | INT4 KV cache / per-token-head KV plugin has quality or accuracy regressions not caught by benchmark | sunshinejnjn | R3 | Low | Medium | Quality regression vs FP8 control (official gate style); document neutrality claim with evidence; not default | S2/S4 |
| R-04 | FlashInfer vendor patch (gated no-op on SM121a) silently not applied or conflicting with distro package | sunshinejnjn | R3 | Medium | Medium | Verify patch actually loads/version; isolate; confirm behavior on GB10 before relying | S2 |
| R-05 | MTP/DFlash2 acceptance unverified on SM121 in vLLM 0.36.0 (support ≠ measured gain; possible drift/loop) | vLLM docs + recipes | R2 | Medium | Medium | Live isolated speculative-decoding test (accept length, drift, quality) before any enable; keep MTP off in production until proven | S2/S4 |
| R-06 | DFlash2 draft model mismatch/quantization issues (fp8 lm_head, block scaling) → low acceptance or degraded quality | community recipes + vLLM docs | R3 | Medium | Medium | Verify draft repo revision; measure acceptance length and quality vs control; block verification on/off comparison | S4 |
| R-07 | PLE (n-gram) host-RAM pressure on 128 GB unified causes swap/OOM at high concurrency | SGLang cookbook / vLLM recipe | R2 | Low-Med | High | Budget ~20.5 GB host RAM; mem-fraction/static tuning; monitor mem_available; cap concurrency; no OOM in soak | S2 |
| R-08 | NVFP4 path accidentally enabled → precision downgrade (forbidden) | IDEAS non-negotiable | R5 | Low (guard) | Critical | Enforce config guard: production FP8 only; block nvfp4 in production scripts; review any nvfp4 flag | S2/S6 |
| R-09 | Engine swap breaks API compatibility (tool/thinking/streaming/alias) | IDEAS P0 | R1 (if handled) | Low | Critical | Contract 11/11 + tool/thinking probes on every candidate before any switch; no switch without parity | S2/S6 |
| R-10 | Third-party image (pilcothink/vllm_spark) undocumented/unpinned → irreproducible, unknown digest | Docker Hub (no overview) | R4/R5 | High (for use) | Medium-High | Not selected as-is; if ever used, pin digest, inspect contents, treat as unverified; do not use for production | S3 (if at all) |
| R-11 | Community benchmark numbers not reproducible on this hardware/config | all community repos | R1 (process) | High | Medium | Independent re-measurement with same prompts/template/sampling/max_tokens (ADR-0007); never copy reported tok/s as our result | S2/S4 |
| R-12 | Single-DGX-Spark resource contention when testing candidates while production runs | ADR-0005 | R1 (process) | Medium | High | Candidate tests in isolated ports/dirs; alternate model loads only in maintenance window or verified no-overlap; no production change | All |
| R-13 | Undocumented Docker image (pilcothink) supply-chain risk (no digest/overview, 8.9 GB) | Docker Hub | R5 | High | Medium-High | Do not use; if used, digest-pin + inspect + SBOM; R5 (no production) | S3 (if at all) |

## Risk posture / rules

- Third-party patches and custom kernels are **R3/R4 at best** and require: code review, source verification, quality regression, independent test, and (for S4) 24 h candidate soak. None are promoted on community-reported numbers alone.
- R5 items (NVFP4 production path, undocumented images, precision downgrade) do not enter production.
- Production path (`:9000` → node13:8000, vLLM 0.36.0 + FP8, MTP/DFlash2 off) remains the golden baseline until a candidate passes all gates (S2/S6) with a verified rollback.
- All candidate testing follows ADR-0005 (isolated environment) and ADR-0007 (same prompts/template/sampling/max_tokens for comparisons).