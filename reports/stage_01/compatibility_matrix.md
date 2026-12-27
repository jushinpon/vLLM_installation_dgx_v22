# Stage 1 — GB10 Backend Compatibility Matrix (S1-AT07)

**Date:** 2026-12-27
**Hardware:** NVIDIA DGX Spark / GB10 (sm_121a), 128 GB unified memory, CUDA 13.0, driver 580.159.03
**Model:** Qwen/Qwen4-35B-A3B-FP8 (35B/3B MoE + 20B PLE + 2B MTP; 1M context; native MTP head)

Legend: ✅ supported/official recipe · ⚠️ caveats/constraints · ❌ not applicable/unsupported · ❓ unverified here (needs live test)

## 1. Engine × precision × speculative strategy

| Engine | FP8 weights | FP8 KV | NVFP4 KV | MTP (native head) | DFlash2 | Notes |
|---|---|---|---|---|---|---|
| vLLM 0.36.0 (current production) | ✅ | ✅ (`--kv-cache-dtype fp8`) | ⚠️ needs nightly + qwen4 image caveats | ✅ method `mtp` (num_speculative_tokens 3; official recipe) | ✅ method `dflash` (needs draft model) | Official recipe for this checkpoint exists; GB10 uses fp8 KV |
| vLLM nightly | ✅ | ✅ | ✅ on SM121 only via nightly | ✅ | ✅ | NVFP4 KV needs nightly (per recipe) |
| SGLang (DGX Spark recipe) | ✅ | ✅ (`--qsa-indexer-dtype fp8_e4m3` + mem-fraction) | ✅ (DGX Spark NVFP4 recipe) | ✅ NEXTN (3/1/4) | ✅ block_size 8 + block verification | Official GB10 recipe with memory guidance |
| TensorFold (flashnext) via community | ✅ (custom kernels) | ⚠️ custom | ⚠️ custom | ⚠️ via vLLM/SGLang host | ✅ default in some recipes | Custom CUDA kernels — R3/R4 risk |
| llama.cpp / Ollama / LM Studio / MLX / LiteRT | ✅ (per model blog) | ⚠️ limited | ⚠️ | ❓ | ❌ | Not production candidates here |

## 2. KV cache dtype matrix (GB10 / SM121a)

| dtype | vLLM | SGLang | GB10 feasibility | Notes |
|---|---|---|---|---|
| `fp8` | ✅ `--kv-cache-dtype fp8` | ✅ qsa indexer fp8_e4m3 | ✅ recommended | Official GB10 path (fp8 KV; NVFP4 KV needs nightly) |
| `fp8_per_token_head` | ⚠️ (plugin path) | ⚠️ | ⚠️ with patch (sunshinejnjn) | Third-party plugin; R3/R4 |
| `fp8_per_block` | ⚠️ (dflash quantization_config) | ⚠️ | ⚠️ | Used inside DFlash2 draft config in community recipes |
| `int4_per_token_head` | ⚠️ (plugin) | ❌ | ⚠️ patch only | Not for production (low precision KV) |
| `nvfp4` | ⚠️ nightly | ✅ DGX Spark recipe | ⚠️ nightly / QSA caveat | Forbidden for production per IDEAS (no precision downgrade of weights; KV NVFP4 is separate but still not in S0/S2 scope without approval) |
| `auto`/default (bf16) | ✅ | ✅ | ✅ | Current vLLM uses fp8 KV (fp8_cache), not bf16 |

## 3. Memory budget on 128 GB unified (GB10)

| Item | FP8 weights | + PLE (n-gram) | Notes |
|---|---|---|---|
| vLLM recipe (official) | ~39.7 GB | ~20.5 GB host RAM (offloaded) | `--gpu-memory-utilization 0.75` leaves host room |
| SGLang GB10 FP8 | ~56 GiB total incl. ~19 GiB PLE | PLE in unified memory | `--mem-fraction-static 0.60` (None/MTP) / `0.65` (DFlash2) → ~29 GiB free RAM |
| NVFP4 (reference only) | ~44 GiB incl. ~19 GiB PLE | — | `--no-ple-offload-embedding`; not a production candidate |

Observation: FP8+PLE fits in 128 GB unified with the documented mem-fraction settings; the current production (vLLM, fp8 KV, gpu 0.75) is consistent with the official recipe's GB10 guidance.

## 4. Speculative decoding compatibility (MTP vs DFlash2)

| | MTP (in-checkpoint head) | DFlash2 (block-diffusion draft) |
|---|---|---|
| vLLM | `{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}` | `{"method":"dflash","model":"RadixArk/Qwen4-35B-A3B-Dflash2","num_speculative_tokens":3,...}` |
| SGLang | `--speculative-algorithm NEXTN --speculative-num-steps 3 --speculative-num-draft-tokens 4` | block_size 8 + `--speculative-use-block-verification` + draft kv dtype bf16 |
| Checkpoint support | Native 1-layer MTP (README) | Separate ~0.8 GB draft repo |
| GB10/SM121 caveat | ❓ acceptance must be measured live | ❓ acceptance must be measured live |
| Risk | Low (official recipe) | Medium (draft model + block verification; community default) |

## 5. Backend / framework notes for GB10

- vLLM: `--disable-flashinfer-autotune` speeds startup; `--max-model-len auto` lowers to fit KV (logged).
- SGLang: sets `--max-running-requests` explicitly (default 48 is high for 128 GB GB10 at high concurrency); radix cache optional.
- Vision encoder: needs R595+ driver / CUDA 13.2; production is text-only (`--language-model-only`).
- PLE (n-gram) table: ~20.5 GB host RAM (vLLM) / ~19 GiB (SGLang FP8) — must be budgeted in unified memory.

## 6. Conclusions

- Both vLLM and SGLang are officially documented for FP8 + MTP + DFlash2 on DGX Spark for this checkpoint.
- GB10-specific hard constraints: FP8 KV (not NVFP4 KV) on the current vLLM image; ~20.5 GB host RAM for PLE; explicit max-running-requests for SGLang.
- MTP/DFlash2 *support* is documented; *acceptance on SM121 in this build* is ❓ and must be a live, isolated measurement (S2/S4) before any claim.
- No NVFP4 path is a production candidate (precision downgrade forbidden).