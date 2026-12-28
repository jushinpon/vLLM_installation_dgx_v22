# PRODUCTION CONFIGURATION (live profile: A2 + 320K, adopted 2026-12-28)

## Endpoint / identity (immutable)
- Public URL: `http://<master>:9000/v1` (nginx) — unchanged
- Model alias: `mel_llm` — unchanged; `/v1/models` now reports `max_model_len: 320000`
- Auth: per-student tokens in `/local_opt/lab-vllm-gateway/config/students_tokens.json` (unchanged)
- Permissions: unchanged (`permission.json` / gateway config)

## Backend
- Host: node13 (DGX Spark GB10, aarch64, Ubuntu 24.04.4, driver 580.159.03, CUDA 13.0)
- Service: `vllm-mel.service` (enabled, Restart=no)
- Listen: 0.0.0.0:8000
- Model: `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8` (FP8 weights unchanged, 33 safetensors, 58.7 GiB; native max_position_embeddings 1,048,576)

## vLLM launch (key args, active profile = A2)
- vllm 0.36.1.dev0+g770a0d5ea (v0.36.0 line), torch 2.14.0+cu130
- `--tensor-parallel-size 1 --dtype auto --gpu-memory-utilization 0.75`
- `--max-model-len 320000 --max-num-batched-tokens 16384 --max-num-seqs 10`
- `--kv-cache-dtype fp8 --enable-prefix-caching --enable-chunked-prefill`
- `--reasoning-parser qwen4 --enable-auto-tool-choice --tool-call-parser qwen4`
- `--no-language-model-only --limit-mm-per-prompt '{"image":8}' --moe-backend triton` (multimodal/vision ENABLED 2026-12-28 10:13 CST)
- **`--spec-method qwen4_exp_mtp --spec-tokens 1`** (Qwen4 native MTP speculative decoding = A2)

Measured at startup: model load 37.4 GiB (incl. vision tower), available KV 29.68 GiB → GPU KV cache 2,258,934 tokens,
max concurrency 7.06x for 320,000-token requests (text-only profile was 2,336,568 tokens / 7.30x).
Vision warmup OK (`qwen_vl_triton_warmup`); image request via :9000 verified ("Blue" for a blue PNG, content+reasoning).
MTP note: Qwen4ExpMTP drafter is text-only ("does not support external multimodal embeddings"); target model verifies all tokens.
MTP: mean acceptance length ~1.74 (bench), draft acceptance ~74% on real prompts, 100% on short probes.

## Measured performance (same harness on GB10; see BENCHMARK_COMPARISON.md)
- c=1 decode median: **51.7–52.4 tok/s** (A2, with/without vision) vs 38.25 (A0 baseline) → +35%
- c=1 TTFT p50 0.126 s; c=10 agg ~190–195 tok/s (aggregate numbers are noisy across repeats; no ranking claim)
- 2h soak x3 (A2/A3/A4): 120 samples each, 0 health/chat failures, 0 OOM/crash
- API contract at :9000: 11/11 PASS; probes (chat, 391, tool call, thinking, streaming, JSON mode) PASS

## Gateway / supervision
- master nginx :9000 -> mel-normalizer 127.0.0.1:8010 -> node13:8000 (systemd `mel-normalizer.service`, installed 2026-12-28 21:01 CST; gateway_config upstream_host/upstream_port)
- watchdog: `/usr/local/sbin/vllm_qwen35b_watchdog.sh` via `/etc/cron.d/vllm_qwen35b_watchdog` (every 2 min);
  its restart profile now carries `--max-model-len=320000 --speculative-method=qwen4_exp_mtp --num-speculative-tokens=1`
  (reinstalled 2026-12-28 01:44; backup `/root/codex_backups_vllm_watchdog/20261228_014455`), PROBE_OK
- candidate path (not production): :8008 -> :8009 gate -> :8081 bifrost -> node13:8000 (deferred, ADR-0004)

## Deploy (only through the repo pipeline)
On master: `cd /home/vLLM_installation_dgx_v22 && bash deploy_qwen4_35b_a3b.sh --all`
(defaults: `MAX_MODEL_LEN=320000`, `SPEC_METHOD=qwen4_exp_mtp`, `SPEC_TOKENS=1`).
Repo files must stay byte-identical to `/home/vLLM_installation_dgx_v22`.

## Backups / rollback
- A0 (no spec, 560000) launcher backup: `/local_opt/vllm-backup-v5/pre_a2_20261228T011151/`
- Pre-320K repo scripts: `/root/codex_backups_a2_320k_20261228/`
- Pre-A2 watchdog: `/root/codex_backups_vllm_watchdog/20261228_014455`
- Golden baselines: `/local_opt/vllm-backup-v5/20261225T223922`, `/local_opt/vllm-backup-v5/golden_baseline_20261227T163413` (SHA256 verified)
- Rollback: restore file(s) → `systemctl restart vllm-mel.service` → `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` (11/11) → `python3 /root/s2/probes.py http://node13:8000`

## Change control
- No model/engine/weight/URL/key/alias/permission change without owner approval; precision stays FP8.
- Soak override for this round: 2h per candidate (owner, ADR-0008); longer soak / leak test / live rollback drill still open (S6).
- Decisions: `DECISIONS.md` ADR-0012 (A2 adopted), ADR-0013 (320K + repo-pipeline deploy).

## Gateway error responses (2026-12-28)

Gateway-generated errors are OpenAI-style JSON
(`{"error":{"message":...,"type":...,"param":null,"code":...}}`, content-type
`application/json`): 401 missing/invalid token, 413 body >100 MB, 429 rate or
concurrency limit (with `Retry-After: 5`), 502 backend unavailable (also emitted
by mel-normalizer when vLLM is down), 504 backend timeout. Upstream vLLM error
bodies (400/404 etc.) pass through unchanged.

## Client notes (reasoning / images)
- `reasoning_effort` via the gateway accepts `none|low|high|xhigh` directly; `minimal/medium/max/off` are rewritten by mel-normalizer (low/high/xhigh/none); a conflict with `chat_template_kwargs.enable_thinking` is resolved (enable_thinking wins). Direct to node13:8000 the native vLLM rule still applies (only none|low|high|xhigh + 400 on conflict).
- Images: send OpenAI-style `image_url` parts; limit 8 images/prompt.
