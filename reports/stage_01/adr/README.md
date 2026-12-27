# ADR-0008 — Stage 1 research outcomes; candidates not promoted

- **Date:** 2026-12-27
- **Status:** accepted
- **Context:** Stage 1 research (S1-AT01..AT10) verified official vLLM/SGLang support for Qwen4-35B-A3B FP8 on DGX Spark, plus 5 community candidates with reported gains.
- **Decision:** No candidate is promoted or deployed. Production remains vLLM 0.36.0 + FP8 KV with MTP/DFlash2 off. Any candidate requires isolated measurement, quality regression, soak, and a verified rollback (S2/S4/S6).
- **Rationale:** Community numbers are author-reported (possibly different hardware/settings); method support ≠ measured acceptance on SM121; IDEAS.md priorities forbid trading compatibility/stability for tokens/s; ADR-0006/0007.
- **Consequences:** S2+ execution is gated; live MTP/DFlash2 tests are required before any enablement; NVFP4/INT4 paths remain non-production.

# ADR-0009 — MTP/DFlash2: document support, require live acceptance before enablement

- **Date:** 2026-12-27
- **Status:** accepted
- **Context:** vLLM and SGLang docs and the official recipes show MTP and DFlash2 for Qwen4-35B-A3B; the checkpoint has a native 1-layer MTP head and a separate DFlash2 draft repo. However, acceptance on sm_121a in vLLM 0.36.0 is not measured here.
- **Decision:** Treat MTP/DFlash2 as *available methods*, not *enabled features*. Any enablement requires a live isolated test measuring acceptance length, drift/quality, and throughput vs the golden baseline, with a rollback path.
- **Rationale:** Avoid shipping an unverified speculative-decoding change that could alter outputs or stall throughput; IDEAS.md requires quality non-inferiority and no unverified changes to production.
- **Consequences:** Production stays MTP/DFlash2 off until a measured pass; add a live acceptance test to S2/S4 plans.

# ADR-0010 — SGLang as an isolated prototype, not a production replacement in S1

- **Date:** 2026-12-27
- **Status:** accepted
- **Context:** SGLang has an official DGX Spark GB10 recipe for this checkpoint (FP8, NEXTN MTP, DFlash2) and NVIDIA documents SGLang on DGX Spark; a community video also favors SGLang for production on 48G, but that is not a DGX Spark 128 GB benchmark.
- **Decision:** SGLang is prototyped in an independent environment (own port/dir/logs) as P3, with the goal of measuring whether it beats the weighted ranking; it is not switched into production in S1/S2.
- **Rationale:** IDEAS.md ADR-0006 (SGLang attempted on official image or marked UNSUPPORTED; vLLM stays golden until a candidate beats it on weighted ranking and passes all Hard Gates); single-GPU resource contention (ADR-0005).
- **Consequences:** Any SGLang production use requires S3/S4/S6 gates and a live-verified rollback; no production change in S1.

# ADR-0011 — Third-party kernels/patches are R3/R4 at best, never R1/R2 by default

- **Date:** 2026-12-27
- **Status:** accepted
- **Context:** Community candidates use TensorFold/flashnext custom CUDA kernels, MXFP8 lm_head/hyper-connection patches, INT4/per-token-head KV plugins, and FlashInfer vendor patches.
- **Decision:** Classify all such third-party patches/kernels as R3/R4 requiring code review, source verification, quality regression, correctness checks (no NaN/Inf), independent testing, and (S4) 24 h soak. R5 items (NVFP4 production, undocumented images, precision downgrade) do not enter production.
- **Rationale:** IDEAS.md Stage 4 risk classes; custom numerics/kernels carry silent-failure and maintenance risk; undocumented images are irreproducible.
- **Consequences:** Patch-based acceleration is gated behind review + soak; no patch is enabled on production without the full gate chain.