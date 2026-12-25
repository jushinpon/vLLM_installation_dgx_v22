# UPSTREAM_RESEARCH.md — Upstream Research (S04)

> Research date: 2026-12-25 (CST). Collected with `gh api` (GitHub metadata)
> and the Hugging Face model API. Every number below is a live API value at
> that time. Nothing was installed and no upstream script was executed.
> Re-verify before acting in a later stage.

## 1. Candidate repositories (official / reference)

| Repository | Stars | Forks | Last push | License | Archived | Relevance to this stack |
|---|---:|---:|---|---|---|---|
| vllm-project/vllm | 99 567 | 26 809 | 2026-12-25 | Apache-2.0 | no | inference engine (production engine) |
| vllm-project/production-stack | 2 782 | 598 | 2026-11-07 | Apache-2.0 | no | K8S reference stack — **not adopted** (no containers in this lab) |
| NVIDIA/dgx-spark-playbooks | 1 562 | 332 | 2026-12-18 | Apache-2.0 | no | official DGX Spark playbooks (top-level: `nvidia/`, `src/`, README) |
| NVIDIA/local-ai-inference-recipes | 49 | 7 | 2026-12-16 | Apache-2.0 | no | NVIDIA local inference recipes |
| eugr/spark-vllm-docker | 2 581 | 444 | 2026-12-25 | MIT | no | community Docker build for dual DGX Spark — reference only (container-based) |
| engineering87/dgxspark-llm-repo | 2 | 0 | 2026-06-12 | MIT | no | stale, low activity |
| trobdev/dgxspark-vllm-qwen | 1 | 0 | 2026-10-20 | MIT | no | small, single-author, no recent activity |
| rafaelkallis/spark-recipes | 0 | 0 | 2026-11-19 | Apache-2.0 | no | tiny; reference only |
| maximhq/bifrost | 10 671 | 1 824 | 2026-12-25 | Apache-2.0 | no | AI gateway (candidate gateway) |
| nginx/nginx | 34 642 | 8 440 | 2026-12-23 | BSD-2-Clause | no | existing edge gateway (in production) |
| flashinfer-ai/flashinfer | 7 179 | 2 028 | 2026-12-23 | Apache-2.0 | no | attention/kernel library (already used by vLLM attention) |
| NVIDIA/TensorRT-Model-Optimizer | 5 867 | 897 | 2026-12-25 | Apache-2.0 | no | quantization tooling (model conversion) |

## 2. Community discovery (GitHub repo search, 2026-12-25)

Queries: `"dgx spark"`, `"GB10 vllm"`, `"nvfp4 vllm"`, `"dflash"`.
Top relevant hits (stars as reported by the API):

| Repository | Stars | Last push | Note |
|---|---:|---|---|
| z-lab/dflash | 6 335 | 2026-12-02 | DFlash reference (block-diffusion speculative decoding) — upstream of DFlash2 |
| tonyd2wild/GLM-5.3-Flash-NVFP4-DFlash2-2x-DGX-Spark | 253 | 2026-09-30 | dual-Spark DFlash2 recipe, documents day-0 bugs |
| MiaAI-Lab/Qwen3.8-27B-DFlash2-EXL3-5.0bpw | 238 | 2026-09-01 | Qwen3.8-27B DFlash2 draft (EXL3) |
| MiaAI-Lab/DeepSeek-v4-Flash-DSpark-2x-DGX-Spark | 1 531 | 2026-10-04 | 2× Spark recipe |
| MiaAI-Lab/sparkDash | 1 042 | 2026-12-22 | multi-Spark monitoring dashboard (not needed; lightweight monitoring preferred) |
| MiaAI-Lab/Qwen3.8-Flash-Next-Single-DGX-Spark | 662 | 2026-10-04 | single-Spark Qwen3.8 recipe |
| mark-ramsey-ri/vllm-dgx-spark | 132 | 2026-06-22 | multi-config vLLM launcher (reference) |
| seanyourhighness/vllm-sm12x-nvfp4-dflash2 | 41 | 2026-08-28 | NVFP4 target/draft/KV DFlash2, 262K context claims |
| kindlingai/glm-5.3-flash-gx10 | 95 | 2026-12-03 | GB10 recipe with 524K context claim |

These are **candidate references**, not endorsements. Their benchmark numbers
are third-party claims and are not reproduced locally.

## 3. vLLM release state

| Item | Value (gh api, 2026-12-25) |
|---|---|
| Latest release | **v0.36.0** (published 2026-12-25T10:21Z) |
| Previous releases | v0.35.0 (2026-12-08), v0.34.0 (2026-11-16), v0.32.0 (2026-10-18), v0.31.0 (2026-10-05) |
| Production | `0.27.2.dev0+g6e448d0ea.d20260923` (commit `6e448d0ea`, patch `patches/vllm_dflash2_20261020.patch`) |
| Gap | ~9 minor releases behind, incl. a release published today |

**Decision D1 (this upgrade cycle):** the candidate inference environment is
built from the **same pinned commit `6e448d0ea` + DFlash2 patch**, i.e. what
the repo already reproduces with `install_vllm-v022.sh --profile qwen38-v0271`.
Reason: the production model + DFlash2 patch are validated only on that tree;
moving to v0.36.0 would require re-porting the patch and a complete
revalidation (S07/S08/S14) and is not required to satisfy any P0/P1 target.
A jump to a newer line is a separate future cycle with its own IDEA.md, and
must re-verify DFlash2 availability there.

## 4. Model availability (Hugging Face API, 2026-12-25)

| Candidate | Found on HF | Downloads (API) | Verdict |
|---|---|---:|---|
| nvidia/Qwen3.8-27B-NVFP4 | yes | 143 585 | current production target — keep |
| incoai/Qwen3.8-27B-DFlash2 | yes | 256 901 | current production DFlash2 draft — keep |
| z-lab/Qwen3.8-27B-DFlash2 | yes | 39 283 | upstream draft (alternative to incoai) — reference |
| Qwen/Qwen4-35B-A3B-FP8 | yes | 506 624 | plan's initial candidate (`Qwen4-35B-A3B`) exists in FP8; evaluate in S07 |
| Qwen4-35B-A3B NVFP4 (official) | **not found** — only community NVFP4 (Shockem/…Basalt, kaushikvira/…, da-z/…) | — | no official NVFP4; do not adopt community quants unattended |
| Qwen4-35B-A3B GGUF variants | many (unsloth, etc.) | millions | GGUF is not the vLLM serving path here |

**Decision D2:** keep `mel_llm` → Qwen3.8-27B-NVFP4 + incoai DFlash2 as the
production backend for this cycle. `Qwen/Qwen4-35B-A3B-FP8` is the only
plan-suggested candidate with an official artifact; it is tested in S07 as a
**challenger** in an isolated environment, and only replaces production if it
passes the same acceptance suite and beats the baseline on the S15/S14
metrics. Public alias remains `mel_llm` in both cases.

## 5. Gateway (Bifrost) state

| Item | Value (gh api, 2026-12-25) |
|---|---|
| Repo | maximhq/bifrost, default branch `dev`, Apache-2.0, 10 671 stars, pushed 2026-12-25T12:49Z |
| Recent releases | `transports/v2.9.2` (2026-12-18), `plugins/routing/v1.4.5`, `plugins/semanticcache/v1.7.13`, `plugins/telemetry/v1.9.13`, `enterprise v2.9.2 base` |
| Self-description | OpenAI-compatible gateway over 23+ providers, Go binary/`npx @maximhq/bifrost`/Docker; admin UI; plugins for routing, caching, telemetry |
| Default port | 8080 |

**Decision D3 (direction for S09/S10):** integration must not replace the
nginx token map (`students_tokens.json`), `permission.json` equivalents, or
the 60 rpm / 2-4-6 concurrency limits — those live in nginx today and are the
protected contract. Candidate pattern: keep nginx as the authenticated edge
(unchanged `:9000` contract) and place Bifrost on an internal listener between
nginx and vLLM, only if it adds a measurable capability (queueing with
admission, provider fallback, metrics) and preserves streaming, tool calling,
cancellation propagation and per-student identity (X-Student-ID). If S09
shows no measurable benefit or breaks the contract, the validated fallback is
"nginx → vLLM with vLLM-native queueing", documented as such (allowed by
DEPLOYMENT_STANDARD.md §16).

## 6. Techniques to evaluate (not yet adopted)

- NVFP4 weights (already in production), FP8 KV cache (already in production), MTP / DFlash2 (in production).
- Chunked prefill + prefix caching (already enabled).
- FlashInfer / attention backend alternatives; CUDA graph modes (`--performance-mode throughput --optimization-level 2` already set).
- Community claims (262K–524K context, dual-Spark 1M) are **not reproducible on one GB10** without local tests; treat as targets only.
- 320K/560K engineering targets: current `--max-model-len 131072`; raising it consumes KV memory and is bounded by the 4.6 GiB idle headroom measured in S02. To be tested progressively in S08.

## 7. Third-party claims vs local measurements

| Claim | Source | Local status |
|---|---|---|
| 27.46 tok/s sequential with DFlash2 (9.63 without) | repo README | reproduced: 26.53 tok/s mean over 3 runs (S02) |
| 262K+ context with NVFP4 + DFlash2 | community repos (seanyourhighness, tonyd2wild) | NOT tested locally |
| 524K / 1M context on GB10 | community repos | NOT tested locally; likely multi-Spark configurations |

## 8. What S05 must decide from this research

1. Tickets for S06 (isolated candidate env), S07 (challenger model), S08 (context/memory envelope), S09 (Bifrost evaluation), S11 (admission), S12 (supervision).
2. Whether `--tool-call-parser` should be `qwen3_coder` or `qwen3_xml` (drift found in S00/S01) — resolve against the vLLM shipped parser list on `node13`.
3. Whether to keep `--max-model-len 131072` as the validated production value while S08 measures higher values.
