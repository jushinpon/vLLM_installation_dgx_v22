# Stage 0 — Stage Report (Golden Baseline Certification)

**Stage:** S0 — Golden Baseline Certification
**Stage ID:** S0
**Status:** **PASS** (Gate G0 PASS — 10/10 S0-AT01..AT10 PASS with evidence)
**Dates:** entry 2026-12-26 23:40 CST; soak completed 2026-12-27 ~14:01 CST; S0 evidence finalized 2026-12-27 ~15:50 CST
**Owner:** MEL lab (NSYSU) / fp8_optimization
**Framework:** idea-to-delivery + stage-gated-atdd

## 1. Objective

Complete the in-flight FP8 soak (`vllm-soak.service`, S16/V5) and certify a reproducible,
verifiable, rollback-able Golden Baseline for the current production vLLM + Qwen4-35B-A3B-FP8
(`mel_llm`) deployment, without modifying production during the soak.

## 2. Prerequisites / protected invariants

- Protected invariants from `PROTECTED_SCOPE.md` honored:
  - No model/engine/param/test-env change on the production path during the soak.
  - FP8 weights unchanged (no NVFP4/INT4 downgrade); vLLM v0.36.0 install untouched.
  - API URL / student keys / alias `mel_llm` / `permission.json` unchanged; 20 real students.
  - Pre-existing backup `/local_opt/vllm-backup-v5/20261225T223922` not deleted (verified 9/9 OK).
  - No secrets written to git/logs/evidence (only hashes; tokens masked).
- ADR-0004 honored: V5 S19 cutover (`:9000` → gate/Bifrost) NOT executed; production stays
  `:9000` → node13:8000. Gate/Bifrost remain the validated candidate path on `:8008`.

## 3. Soak result (S16)

- `complete_24h: true`, elapsed 24.17 h, 290/290 cycles (0..289, none missing),
  window 2026-12-26T13:55:30+0800 → 2026-12-27T14:00:31+0800.
- Public chat 290/290 OK; candidate chat 97/97 OK when probed; 0 failures.
- 0 OOM (dmesg/vLLM/kernel), 0 watchdog failures, single MainPID 126650, single wd_last_restart.
- mem available min 27709 MiB, KV usage max 0.1985, max concurrent requests 3.0.
- `vllm-soak.service` disabled+stopped after harvest; `s16soak` removed; students back to 20.

## 4. Acceptance tests (S0-AT01..AT10) — all PASS with evidence

| ID | Test | Result | Evidence |
|---|---|---|---|
| AT01 | soak start/end/conditions | PASS | evidence/S16/S16-acceptance.json |
| AT02 | no unexpected OOM | PASS (0/0/0) | evidence/S16/S16-acceptance.json |
| AT03 | no unexpected crash | PASS (1 PID, 0 wd restarts) | evidence/S16/S16-acceptance.json |
| AT04 | no GPU/CUDA/driver fatal | PASS (nvidia-smi OK, no Xid/NVRM/dmesg OOM) | raw_logs/node13_gpu.txt |
| AT05 | API auth & permission | PASS (contract 11/11, bad token 401, 20 students) | api_compatibility_contract.md |
| AT06 | model alias identical | PASS (ids=[mel_llm], 560000) | api_compatibility_contract.md |
| AT07 | tool calling + thinking | PASS (calculator tool_calls; reasoning 146/60 tokens when on, 0 when off) | api_compatibility_contract.md |
| AT08 | reproducible benchmark | PASS (47 ok requests + 7 summaries; conc_10 212.9 tok/s; students 20 after) | baseline_benchmark.json + raw_logs/s14_results.jsonl |
| AT09 | Golden Baseline backup | PASS (18 files, SHA256SUMS OK, restore-to-temp PASS) | /local_opt/vllm-backup-v5/golden_baseline_20261227T155000Z/ |
| AT10 | rollback feasible | PASS (20261225T223922 9/9 OK; restore-to-temp PASS) | rollback_manifest.json |

## 5. Deliverables produced

- `reports/stage_00/baseline_manifest.json` (v2, COMPLETE)
- `reports/stage_00/baseline_benchmark.json`
- `reports/stage_00/baseline_soak_report.md`
- `reports/stage_00/api_compatibility_contract.md`
- `reports/stage_00/rollback_manifest.json`
- `reports/stage_00/test_results.json`
- `reports/stage_00/review_report.md`
- `reports/stage_00/gate_decision.json`
- `reports/stage_00/stage_report.md` (this file)
- `reports/stage_00/raw_logs/` (s14_results.jsonl, weights_sha256.txt)
- `evidence/S16/` (raw soak samples, parsed 290 records, S16-acceptance.json/.md)
- `/local_opt/vllm-backup-v5/golden_baseline_20261227T155000Z/` (18 files, root-only)

## 6. Known limitations / honest notes

- Soak harness does not report `gpu_mem_used_MiB` (null all cycles); GPU-memory evidence uses
  node13 `mem_available_MiB`; GPU health is covered by nvidia-smi/journal (AT04).
- 193 soak cycles lacked the candidate probe (harness payload), not failures.
- Live rollback of a *deliberately changed* config is not performed in S0 (no production change
  in S0); rollback feasibility is verified via checksum-verified restore-to-temp and the intact
  pre-existing backup. A live cutover/rollback test belongs to a candidate stage (S2/S6) with a
  maintenance window.
- `slurmd.service` on master is failed since 2026-12-14 (pre-existing, unrelated); not touched.
- Master's `/home/vLLM_installation_dgx_v22` checkout is on branch `main` (older layout, no
  `reports/`); S0 artifacts were added to `reports/stage_00/` there as new files, and the
  authoritative FP8 repo is the mirror on branch `v5-stage-gated`.

## 7. Gate G0 decision

**PASS.** S0-AT01..AT10 all PASS with real evidence (tool output on hand). No production changes
were made. Stage 1 (Research) may begin.

See `gate_decision.json` and `review_report.md`.