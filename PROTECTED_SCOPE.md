# PROTECTED_SCOPE.md — protected invariants for fp8_optimization

Default-deny: anything not listed as in-scope in a stage's `stage_plan.md` is read-only.

## Immutable (P0/P1)

1. **Student-facing contract**
   - API URL `https://…:9000/v1` (nginx `:9000`, `/etc/nginx/conf.d/vllm-gateway.conf`)
   - student API keys in `/local_opt/lab-vllm-gateway/config/students_tokens.json` (0600, 20 real students;
     no key rotation, no edits by this project)
   - model alias `mel_llm` (must be identical: `/v1/models` id `mel_llm`)
   - `permission.json` / per-student limits (rpm / max_concurrent / allow_ip) unchanged
   - `/local_opt/lab-vllm-gateway/config/gateway_config.json` (0600) topology fields unchanged
2. **Running soak (S16/V5 = Stage 0 source)**
   - `vllm-soak.service` on master, `/root/soak_status.json`, `/root/soak_samples.jsonl`
   - until 2026-12-27 13:55:30 CST: no model/engine/param/test-env change on the production path
     (`:9000` → node13:8000), no restart except the planned S17-type tests (only after soak passes)
3. **Production vLLM**
   - FP8 weights `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8` (no downgrade to NVFP4/INT4)
   - `vllm-mel.service` on node13 (`Restart=no`; watchdog cron on master is the single restart authority)
   - `vllm v0.36.0` at `/local_opt/vllm-install-qwen38-v0271`
4. **Secrets** — never in git / logs / evidence / chat:
   - `/local_opt/lab-vllm-gateway/config/students_tokens.json`
   - `/etc/bifrost/secrets.env` (`/root/.bifrost_secrets` symlink)
   - `/root/.bifrost_secrets`, SSH keys; admin outputs keep `***<last4>` masking
5. **Backups / rollback**
   - `/local_opt/vllm-backup-v5/20261225T223922` (SHA256SUMS)
   - `/root/codex_backups_vllm_watchdog/*`, `/root/vlm_watchdog_pre_s12.sh`
   - `ROLLBACK_PLAN.md`, `rollback_manifest.json` (to be produced in S0)
6. **Existing V5 pipeline artifacts**
   - `TASK_STATE.json`, `.durable-all/state.json`, `evidence/S00..S15` are owned by the V5 run;
     the FP8 project uses `FP8_TASK_STATE.json` (see DECISIONS ADR-0001) and `reports/`.

## In-scope (stage-gated, explicit per stage)

- New candidate environments (separate ports/dirs/logs; never overwrite production)
- New benchmark/test/collection scripts under `benchmarks/`, `tests/`, `scripts/research/…`
- Docs under `docs/fp8_optimization/`, `reports/`, `adr/`, `tickets/`
- Production change only at S7 after G6 PASS and after a live-verified rollback path exists.
