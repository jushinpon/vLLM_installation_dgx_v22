# HANDOFF.md — V5.0 deployment (Qwen4 cycle) — updated 2026-12-26 14:05 CST

## 2026-12-26 23:40 CST — NEW PLAN ENTERED: IDEAS.md (fp8_optimization)

Owner brief "DGX Spark Qwen4-35B-A3B FP8 高穩定性與高吞吐量最佳化計畫" is now the active plan.
- Framework: skill `idea-to-delivery` + `stage-gated-atdd` loaded; entry gate PASS
  (`validate-ideas.py` on `IDEAS.md`, 21 KB).
- Governance: `DECISIONS.md` (ADR-0001..0007), `PROTECTED_SCOPE.md`, `STAGES.md`,
  `VERIFICATION_PLAN.md`, `REQUIREMENTS_TRACEABILITY.md`, `FP8_TASK_STATE.json`.
- Stage 0 (Golden Baseline Certification) = IN_PROGRESS, blocked only on the running soak
  (`vllm-soak.service`; at 23:37 CST: 9.67 h / 24 h, 117 cycles, 0 failures; `complete_24h` ~ 2026-12-27 13:55:30).
  Plan: `reports/stage_00/stage_plan.md`, gate: `reports/stage_00/gate_decision.json` (PENDING).
- ADR-0004: V5 S19 cutover (:9000 -> gate/Bifrost) is DEFERRED/not executed; production path
  stays :9000 -> node13:8000 for the baseline. V5 resume cron updated accordingly.
- On resume after soak: harvest S16 evidence -> remove s16soak -> Stage 0 AT01..AT10 -> G0 ->
  Stage 1 research (ego-lite verified sources). Do not modify production during soak.

## Status
S00–S15 **PASS** (evidence under `evidence/S0x/..S15/`), **S16 soak RUNNING**,
S17–S21 pending.

## Live topology
- Production student path: `:9000` nginx (auth map, 60 rpm, limit_conn) → `node13:8000` vLLM
  `mel_llm` = Qwen4-35B-A3B-FP8, vLLM 0.36.1.dev0+g770a0d5ea (tag v0.36.0) under
  **systemd `vllm-mel.service`** (node13, enabled, Restart=no), launch script
  `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh` with
  `--gpu-memory-utilization 0.75 --max-model-len 560000 --max-num-seqs 10
  --max-num-batched-tokens 16384 --kv-cache-dtype fp8 --language-model-only
  --moe-backend triton --reasoning-parser qwen4 --tool-call-parser qwen4`.
- Candidate path: `:8008` nginx → admission gate `127.0.0.1:8009` (py3.6,
  `/local_opt/lab-vllm-gateway/admission_gate.py`, systemd `admission-gate.service`) →
  Bifrost `127.0.0.1:8081` (v2.9.2, systemd `bifrost.service`, SQLite config store,
  provider `vllm -> node13:8000`, `allow_private_network`, `max_retries 3` to mask
  stale keep-alive 502s) → vLLM. Both paths contract 11/11.
- Watchdog (master): `/usr/local/sbin/vllm_qwen35b_watchdog.sh` + `/etc/cron.d/vllm_qwen35b_watchdog`
  every 2 min — single restart authority; qwen4 restart profile; busy classification
  (`kind=busy_health_ok` → no restart); component checks (nginx/gate/bifrost);
  forensics fixed (single-line ssh); cooldown 900 s; flock.
- Secrets: `/etc/bifrost/secrets.env` (0600) ← `/root/.bifrost_secrets` symlink;
  `students_tokens.json` 0600 (20 real students), `gateway_config.json` 0600.
- **Soak running**: systemd `vllm-soak.service` on master started 13:55:30 CST 2026-12-26,
  `SOAK_HOURS=24.1` → `/root/soak_status.json` gets `complete_24h: true` at
  **2026-12-27 ~13:56 CST** and the script exits ~14:01; samples `/root/soak_samples.jsonl`
  (every 5 min, ~290 cycles) with public+candidate chat, component health, node13 mem/KV/
  MainPID/OOM, watchdog state. Student `s16soak` (rpm 600, concurrent 2) exists for the soak.

## Decisions
- S08 config: 560K context, gpu 0.75, kv fp8, max_num_seqs 10; MTP deferred (not adopted in S14).
- S09/S10: Bifrost as internal hop with VK `lab-internal`; students never talk to Bifrost;
  candidate listener on 8008 (SELinux http_port_t forbids 9051); `/v1/models` alias
  normalised with `sub_filter_types application/json`.
- S11: gate params 10/4/20/2/1.5M/120 s/5 s (`ADMISSION_POLICY.md`).
- S12: `Restart=no` on all systemd units (watchdog = single recovery authority).
- S13: tokens masked in admin output (`***<last4>`), set-student-limits fixed, manager
  defaults updated to the Qwen4 profile.
- S15: Bifrost provider `max_retries=3` (retry_backoff 100–1000 ms) to clear stale
  keep-alive 502s; do not wait < 3 s after add-student before sending traffic (nginx
  reload race observed once: 2×401).

## S16 completion checklist (do first on resume)
1. `ssh cluster195-root 'cat /root/soak_status.json'` → `complete_24h: true`, `fail_public`/`fail_candidate` == 0 or explain.
2. Harvest: copy `/root/soak_samples.jsonl` and `/root/soak_status.json` into `evidence/S16/`,
   compute summary (cycles, min mem available, max kv, any non-200, OOM counts, wd restarts,
   MainPID changes) → write `evidence/S16/S16-acceptance.json` (status PASS only if 24 h
   covered, no unexpected restarts/OOM, success ≥ 99 %).
3. `systemctl disable --now vllm-soak.service`; remove soak student:
   `perl deploy_nginx_gateway_v022_qwen35b.pl remove-student --student-id=s16soak`
   (verify students file back to 20).
4. Update TASK_STATE S16 PASS, commit.
5. Run S17: `bash /home/vLLM_installation_dgx_v22/scripts/s17_regression.sh`
   (script in repo `scripts/s17_regression.sh` — push to master first). It writes
   `/root/s17_result.json`; copy to `evidence/S17/S17-acceptance.json`. It restarts vLLM
   once via watchdog (~3–4 min downtime) and restarts bifrost/gate/nginx.
6. S18 code review of the diff (git log v5-stage-gated vs baseline), fix P0/P1 findings.
7. S19 cutover per `CUTOVER_PLAN.md` (switch :9000 upstream to gate :8009 + VK injection),
   verify contract 11/11 + student path, 15–30 min monitor, rollback ready.
8. S20 final verification, S21 docs + release (tag), final report.

## Repo state
`E:\Hermes_projects\temp_mirror_repos\vLLM_installation_dgx_v22` (mirror of
`/home/vLLM_installation_dgx_v22` on master + shared scripts). Branch `v5-stage-gated`,
HEAD after S15 + SPEC amendments + S16 start. Pushed to GitHub.
Docs on master: SPEC.md ROLLBACK_PLAN.md MEMORY_BUDGET.md OOM_PREVENTION.md ADMISSION_POLICY.md
BIFROST_CAPABILITY_REPORT.md SUPERVISION.md MANAGEMENT.md STRESS_TEST_REPORT.md
TOKENS_PER_SECOND_REPORT.md CUTOVER_PLAN.md.

## Commands / facts
- contract: `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` (11/11)
- watchdog manual run: `bash /usr/local/sbin/vllm_qwen35b_watchdog.sh`
- deploy/qwen4 profile: `cd /home/vLLM_installation_dgx_v22 && MAX_MODEL_LEN=560000 bash deploy_qwen4_35b_a3b.sh --deploy|--watchdog`
- gate state: `curl -s http://127.0.0.1:8009/_admission/state`
- gate log: `journalctl -u admission-gate.service`
- bench: `python3 scripts/s14_benchmark.py all` (needs s14c1..10 synthetic students — see scripts/stage_helpers/s14_run.sh)

## 2026-12-27 16:45 CST — S0 + S1 COMPLETE (fp8_optimization)

- S16 soak harvested: complete_24h true, 290/290 cycles, 0 public/candidate failures, 0 OOM, 0 watchdog restarts, single MainPID 126650. vllm-soak.service disabled+stopped; s16soak removed; students back to 20.
- S0 PASS (G0): baseline_manifest.json (v2 COMPLETE), baseline_benchmark.json (S14 rerun: single 37.3 / c10 212.9 tok/s, 47 ok requests), baseline_soak_report.md, api_compatibility_contract.md (11/11 + tool/thinking probes), rollback_manifest.json, test_results.json (10/10), review_report.md, gate_decision.json, stage_report.md; raw_logs/ (s14_results.jsonl, weights_sha256.txt).
- Golden baseline backup: /local_opt/vllm-backup-v5/golden_baseline_20261227T155000Z (18 files, SHA256SUMS OK, restore-to-temp PASS). Pre-existing 20261225T223922 verified intact (9/9), not deleted.
- S1 PASS (G1): research_report.md, verified_sources.json (7 official + 5 community, all opened via ego-lite mel_ai Profile 5; YouTube g8m6e0VrgLE verified), compatibility_matrix.md, risk_register.md (R1-R5), prototype_plan.md (P1-P4), SPEC.md, tickets/, adr/ (ADR-0008..0011).
- ADRs: 0008 no candidate promoted; 0009 MTP/DFlash2 = available methods, live acceptance deferred to S2/S4; 0010 SGLang isolated prototype only; 0011 third-party kernels R3/R4 at best, R5 never prod.
- FP8_TASK_STATE.json: current_stage S1, S0 PASS, S1 PASS. Branch v5-stage-gated @ ee86709 pushed to GitHub (S0+S1).
- Production unchanged: :9000 contract 11/11, 20 students, vllm-mel active (126650), soak inactive. Not run per scope: V5 S17/S19, S2+ execution.
- Master /home/vLLM_installation_dgx_v22 has reports/stage_00 + reports/stage_01 added (new files); master checkout is on branch main (older layout).
