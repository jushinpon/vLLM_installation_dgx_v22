# IDEA.md — Current Objectives

## Current project

Laboratory LLM Infrastructure — Permanent Autonomous Deployment, Stage-Gated
TDD, Reliability, and Performance Optimization, Master Plan V5.0.

- Repo: https://github.com/jushinpon/vLLM_installation_dgx_v22
- Active development branch: `v5-stage-gated` (from `main` @ `abcad20`)
- Standard: `DEPLOYMENT_STANDARD.md` (V5.0)
- Methodology: `STAGE_GATED_TDD.md`
- State: `TASK_STATE.json`

## Objective

Upgrade the existing laboratory inference service (nginx gateway on `master`,
vLLM on `node13`, DGX Spark GB10, 128 GB unified memory, aarch64) so that
about ten research students and their autonomous agents get reliable daily
service, with zero student-side configuration changes, proactive OOM
prevention, fair multi-user scheduling, validated watchdog/systemd recovery,
and a complete reproducible tokens-per-second report.

## Current production profile (as found at S00, 2026-12-25)

| Item | Value |
|---|---|
| Public alias / served name | `mel_llm` |
| Backend model | `/local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4` |
| Speculative decoding | DFlash2, 7 tokens (`incoai-Qwen3.8-27B-DFlash2`) |
| vLLM | `0.27.2.dev0+g6e448d0ea.d20260923` (commit `6e448d0e`) |
| torch / transformers | `2.13.0+cu130` / `5.17.0` |
| Driver / CUDA | 580.159.03 / CUDA 13.0 |
| `--max-model-len` | 131072 (current) |
| `--gpu-memory-utilization` | 0.85 |
| `--max-num-seqs` / `--max-num-batched-tokens` | 10 / 16384 |
| `--kv-cache-dtype` | fp8 |
| Thinking default | disabled (`enable_thinking=false`) |
| Gateway | nginx 1.14.1, port 9000, 60 rpm/student, 4 concurrent default (6 for dsh/hermes/jsp, 2 for vps) |
| Watchdog | cron every 2 min, 3 failures → restart, 15 min cooldown |

## Targets to establish (engineering targets, not guarantees)

- Primary context 320,000 tokens; extended 560,000 tokens — only if measured
  stable; otherwise record the highest stable configuration.
- Ten students with multiple agents, bounded fair queueing, no starvation.
- Zero OOM / zero unexpected restarts in the supported normal workload.
- Minimum 24 h soak test (prefer 72 h).

## Open decisions (to be resolved in S04 / S05)

1. Whether vLLM should run under systemd on `node13` and the watchdog move
   from cron to a systemd timer on `master`.
2. Whether Bifrost can be integrated without replacing nginx authentication or
   breaking `permission.json` compatibility; otherwise a validated fallback.
3. Memory-safe context length and concurrency envelope for ten students.
4. Whether the launch incoherence (running process uses
   `--tool-call-parser qwen3_coder`; on-disk
   `launch_vllm_v022_qwen35b_node13.sh` has `qwen3_xml`) is intended.

## Maintenance authorization (needed from the repository owner)

Read-only inspection and documentation are authorized. Changes to production
services (install, restart, model switch, nginx regeneration, cron→systemd
cutover, benchmarks on live service) require an explicitly recorded
`authorized_scope` in `TASK_STATE.json`.
