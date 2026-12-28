# MEMORY_BUDGET.md — measured budget for Qwen4-35B-A3B-FP8 on node13 (GB10, 124.5 GiB unified)

Source: `evidence/S08/S08-acceptance.json` (vLLM v0.36.0, 2026-12-26).

## Measured profiles (all with `--gpu-memory-utilization 0.75 --kv-cache-dtype fp8 --language-model-only`)

| max-model-len | model load | available KV | KV cache tokens | concurrency at full ctx | free outside KV | mem available (idle `free -m`) | smoke |
|---|---|---|---|---|---|---|---|
| 131,072 | 35.46 GiB | 33.54 GiB | 2,547,280 | 19.43x | 23.56 GiB | 24,637 MiB | PASS |
| 320,000 | 35.46 GiB | 32.1 GiB | 2,788,848 | 8.72x | 24.34 GiB | 27,831 MiB | PASS |
| **560,000 (chosen)** | 35.46 GiB | 32.2 GiB | 2,884,301 | 5.15x | 24.36 GiB | 27,726 MiB | PASS |

Long-context proof at 560K: a **340,001-token prompt** completed in 60.5 s
(5,619.5 prompt tok/s, 8 completion tokens) — `evidence/S08`.

## Chosen production configuration

```
--max-model-len 560000
--gpu-memory-utilization 0.75
--max-num-seqs 10
--max-num-batched-tokens 16384
--kv-cache-dtype fp8
--language-model-only
--moe-backend triton
```

- `gpu_memory_utilization 0.75` is the upstream GB10 recipe value: it caps the
  instance at 91.22 GiB and leaves ~24 GiB of device memory outside the KV
  cache and ~27.7 GiB host-visible available at idle (target ≥ 8 GiB, minimum
  4 GiB — met with margin).
- KV capacity 2.88M tokens = 5.15 concurrent 560K requests, 8.72 at 320K,
  ~22 at 131K.
- Conservative fallback (if a 10-user load test shows pressure): max-model-len
  131072, gpu util 0.70 — both start clean (0.70 not yet measured; verified
  fallback today is 131072 @ 0.75, the deployed S07 profile).

## Evaluated and rejected / deferred

| option | status | reason |
|---|---|---|
| `--kv-cache-dtype nvfp4` | rejected | needs nightly vLLM for SM121 (upstream recipe note) |
| BF16 weights variant (72.7 GB) | rejected | 72.7 GiB weights leave no KV room on 124.5 GiB |
| MTP speculative decoding (`--speculative-config {"method":"mtp","num_speculative_tokens":3}`) | deferred to S14 | upstream feature available; baseline stability first; costs KV/compute |
| vision encoder (multimodal) | **ENABLED 2026-12-28** | tested on driver 580.159.03 with vLLM 0.36: works (model load 37.4 GiB, KV 2,258,934 tokens / 7.06x @320K, image QA via :9000 OK). Earlier R595 note was an untested upstream recipe claim. |
| `max_num_seqs` > 10 | not yet tested | validate in S14/S15 against KV and latency |

## How to re-measure

```
MAX_MODEL_LEN=560000 bash deploy_qwen4_35b_a3b.sh --deploy     # on master
ssh node13 'tr "\r" "\n" < /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | grep -aE "GPU KV cache size|Model loading took|Available KV" | tail -5'
```
