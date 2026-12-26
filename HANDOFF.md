# HANDOFF.md — V5.0 deployment (Qwen4 cycle) — 2026-12-26 12:56 CST

## Task
Deploy the V5.0 upgrade of the MEL lab vLLM service on cluster195 master + node13
(GB10): new vLLM + new model (Qwen4-35B-A3B-FP8 replaces Qwen3.8-27B), gateway
integration (Bifrost + nginx), adaptive admission, supervision, benchmarking,
stress/soak, cutover, docs. Plan: `DEPLOYMENT_STANDARD.md`; spec: `SPEC.md`;
per-stage state: `TASK_STATE.json` (S00–S21) + `.durable-all/state.json`.

## Current phase
**S12 — Watchdog and service supervision (active).** S00–S11 PASS.

## Live topology right now (2026-12-26 12:55 CST)
- **Production student path (unchanged for students)**: `:9000` nginx → `node13:8000` vLLM
  `mel_llm` = Qwen4-35B-A3B-FP8, vLLM 0.36.1.dev0+g770a0d5ea (tag v0.36.0),
  `--gpu-memory-utilization 0.75 --max-model-len 560000 --kv-cache-dtype fp8
  --language-model-only --reasoning-parser qwen4 --tool-call-parser qwen4 --moe-backend triton`
  (deployed via `MAX_MODEL_LEN=560000 bash deploy_qwen4_35b_a3b.sh --deploy`; watchdog
  reinstalled with the same profile).
- **Candidate path (isolated, additive)**: `:8008` nginx (`zz-vllm-gateway-candidate-bifrost.conf`)
  → admission gate `127.0.0.1:8009` → Bifrost `127.0.0.1:8081` → `node13:8000`.
  Contract 11/11 on :8008. Installed by:
  - Bifrost v2.9.2: `/local_opt/bifrost/bifrost-http`, config `/local_opt/bifrost/config.json`
    (SQLite config store `config.db`, logs_store disabled), admin auth on, virtual key
    `lab-internal` (sk-bf-…), secrets in `/root/.bifrost_secrets` (0600).
  - Admission gate: `/local_opt/lab-vllm-gateway/admission_gate.py` (py3.6), pid file
    `admission_gate.pid`, defaults in `ADMISSION_POLICY.md`.
- **Watchdog (master)**: `/usr/local/sbin/vllm_qwen35b_watchdog.sh` + cron, reinstalled for
  Qwen4 (`PROBE_OK` 01:44), backup `/root/codex_backups_vllm_watchdog/20261226_014420`.

## Decisions (recorded in TASK_STATE/decision logs)
- D1 (earlier) stay pinned was superseded: Qwen4 needs vLLM ≥ 0.36.0 → original runtime root
  upgraded in place to v0.36.0; old env at `/local_opt/vllm-install-qwen38-v0271.bak.20261225231002`.
- S08: max_model_len 560000 (KV 2.88M tok, 5.15× at 560K; 340,001-token prompt served 60.5 s),
  gpu util 0.75, max_num_seqs 10, kv fp8, MTP deferred, vision disabled (needs R595 driver).
- S09: Bifrost used as internal hop with its own SQLite governance; logs_store off (privacy);
  students never talk to Bifrost directly.
- S10: candidate nginx listener on 8008 (SELinux http_port_t; 9051 was denied), VK injected
  by nginx, student credentials stripped, `/v1/models` alias normalised via
  `sub_filter_types application/json`.
- S11: admission gate params (10 running / 4 per student / queue 20 / 2 per student /
  1.5M token budget / 120 s wait / 5 s Retry-After).
- S12 next: keep single recovery authority — systemd Restart=? must not race the cron watchdog
  (decide: systemd `Restart=no` + watchdog authority, or disable watchdog and use systemd).
  Must satisfy SPEC §6 (single authority, classification before restart, forensics fix,
  auto start after power cycle).

## Files changed this session (repo `v5-stage-gated`, commits c63b830, 274f924, next)
- `install_vllm-v022.sh` (profile qwen4-v036, apply_qwen4_compat, torchvision 0.29.1)
- `apply_vllm_dflash2_patch_20261020.sh` (PATCH_SOURCE path fix)
- `deploy_vllm4dgx_v022_qwen35b.pl` (triton 3.8.0 accepted, VLLM_ENGINE_READY_TIMEOUT_S=1800)
- `manage_lab_vllm_nginx_from_master_v022_qwen35b.pl` (empty options forwarded so defaults can be cleared)
- `smoke_test_vllm_v022_qwen35b_a3b.sh` (triton default 3.8.0)
- `deploy_qwen4_35b_a3b.sh` (new; MAX_MODEL_LEN/GPU_MEM_UTIL/MAX_NUM_SEQS env tunables)
- `MEMORY_BUDGET.md`, `OOM_PREVENTION.md`, `BIFROST_CAPABILITY_REPORT.md`, `ADMISSION_POLICY.md`
- `scripts/admission_gate.py`; `scripts/stage_helpers/*` (bootstrap/nginx/start/test helpers)
- `tests/api_contract_check.sh` (GW overridable via env)
- `evidence/S06..S11/S0*-acceptance.json`; `TASK_STATE.json`; `.durable-all/state.json`

## Verification (exact commands)
- S06: `bash /tmp/S06_env_check.sh /local_opt/vllm-install-qwen38-v0271` on node13 → 9 PASS lines.
- S07: `perl manage_lab_vllm_nginx_from_master_v022_qwen35b.pl ... backend-restart ...` → `RESTART OK`,
  smoke `[PASS]`, `tests/api_contract_check.sh` 11/11.
- S08: three deploys at 131072/320000/560000; `tr "\r" "\n" < .../vllm_server.log | grep -aE "GPU KV cache size"`;
  340,001-token completion via `/v1/completions` (60.5 s).
- S09: `bash /root/s09_bifrost_test.sh` (models/chat/stream/tools/reasoning) + `bash /root/s09_rl.sh` (429 rate limit).
- S10: `GW=http://127.0.0.1:8008 bash /root/api_contract_check.sh` → passed=11 failed=0.
- S11: `python3 /root/s11_gate_test.py overload|student`, `/root/s11_cancel3.py` (release 0.5 s),
  `/root/s11_fair.py fairness`, `/root/s11_token_test.sh` (429 overload_token_budget).

## Unfinished (S12–S21)
- S12 supervision (systemd units, classification, forensics, single authority).
- S13 management integration (Perl/Bash verbs, status must not print tokens, topology overridable, systemd install/rollback in manager, docs).
- S14 benchmark (also test MTP, max_num_seqs), S15 10-student stress, **S16 soak ≥ 24 h (calendar time)**,
  S17 regression/security/recovery, S18 code review, S19 production cutover of :9000 path
  (decide: direct vLLM vs gate vs Bifrost; rollback ready), S20 final verification, S21 docs+release.
- SPEC §2 still says vLLM 0.27.2/NVFP4/D1-D2 — SPEC.md needs the S08/S09 amendments.

## Exact next step (S12)
1. Write systemd unit `vllm-mel.service` on node13 running the generated launch script
   (`/local_opt/vllm-service-qwen35b/hosts/node13/bin/launch_vllm_v022_qwen35b_node13.sh`),
   `Restart=no` (watchdog stays the single recovery authority) + `systemctl enable`;
   verify `systemctl start vllm-mel` boots the service and `systemctl stop` stops it.
2. systemd units on master for `bifrost.service` and `admission-gate.service` (loopback binds).
3. Watchdog: add failure classification (busy/long-prefill vs real failure) before restart,
   fix forensics capture (`node13_capture_path.log` currently empty), keep flock + cooldown.
4. Evidence `evidence/S12/S12-acceptance.json`, update TASK_STATE, commit.

## State snapshot
S00–S11 PASS (evidence in `evidence/`), S12 READY/active, S13–S21 pending.
No open blockers. Money/time-sensitive item: S16 needs ≥24 h wall time — start it as soon as
S15 passes (do not wait for a time-of-day window).
