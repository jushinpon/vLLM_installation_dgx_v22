# SUPERVISION.md — S12 service supervision (as built on 2026-12-26)

## Units

| Host | Unit | Purpose | Restart policy |
|---|---|---|---|
| node13 | `vllm-mel.service` (enabled) | ExecStart = `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh`, stdout appended to `.../hosts/node13/logs/vllm_server.log` | `Restart=no` |
| master | `bifrost.service` (enabled) | `/local_opt/bifrost/bifrost-http` on `127.0.0.1:8081`, env from `/etc/bifrost/secrets.env` | `Restart=no` |
| master | `admission-gate.service` (enabled) | `/local_opt/lab-vllm-gateway/admission_gate.py` on `127.0.0.1:8009` | `Restart=no` |

`Restart=no` on purpose: the **cron watchdog** is the single recovery authority
(no competing restarters). systemd provides boot-time start and lifecycle
(`systemctl start|stop|restart vllm-mel`), and the manager's deployer uses
`systemctl restart vllm-mel.service` when the unit exists.

## Watchdog (master) — `/usr/local/sbin/vllm_qwen35b_watchdog.sh`

- Triggered by `/etc/cron.d/vllm_qwen35b_watchdog` every 2 minutes.
- Single-instance via `flock /run/vllm_qwen35b_watchdog.lock` (a second copy exits silently).
- Maintenance marker `/var/lib/vllm_qwen35b_watchdog/maintenance` (max age 1500 s) → `PROBE_SKIPPED`.
- Components check (`COMPONENTS nginx=.. gate=.. bifrost=..`): nginx `:9000/healthz`,
  gate `:8009/_admission/state`, bifrost `:8081/health`; unhealthy components are
  restarted via `systemctl restart` (nginx: `nginx -t` then reload, else restart).
- Backend probe: `/health` → `/v1/models` (mel_llm) → one chat completion, 240 s timeout.
  - `kind=busy_health_ok` (completion timeout while `/health` still 200) → `CLASSIFY busy_or_long_prefill action=no_restart`, fail_count reset.
  - `kind=health_check|model_missing|gen_failed|gen_timeout_or_error` → counts a failure.
  - Failure log includes `backend_process=running|missing` (pgrep `[v]llm.entrypoints.openai.api_server`).
- 3 consecutive failures → forensics capture (master dir
  `/var/lib/vllm_qwen35b_watchdog/forensics/<id>/` incl. `node13_capture_path.log`
  with the node13 capture path) → `RESTART_BEGIN` → manager `backend-restart` with the
  **Qwen4 profile** (max-model-len 560000, kv fp8, parsers qwen4, language-only, clears
  dflash/mm/thinking defaults) → smoke → `RESTART_OK`.
- Restart cooldown 900 s (`RESTART_SKIPPED cooldown_active`).

## Cron migration procedure (not executed; documented)

1. Verify `systemctl status vllm-mel bifrost admission-gate` and one clean watchdog run.
2. Create `vllm-watchdog.service` (Type=oneshot, ExecStart=/usr/local/sbin/vllm_qwen35b_watchdog.sh)
   + `vllm-watchdog.timer` (OnUnitActiveSec=120s, OnBootSec=180s).
3. `systemctl enable --now vllm-watchdog.timer` then remove `/etc/cron.d/vllm_qwen35b_watchdog`.
4. Confirm `journalctl -u vllm-watchdog` shows the 2-minute runs; then keep 24 h.
5. Rollback: reinstall cron from `/root/codex_backups_vllm_watchdog/<ts>/`, disable the timer.

## Backups

- `/root/codex_backups_vllm_watchdog/<timestamp>/` (watchdog, cron, logrotate) —
  created by every `install-watchdog`.
- `/root/vlm_watchdog_pre_s12.sh` — pre-S12 copy.
- `/home/vLLM_installation_dgx_v22/*.pre_s12` — pre-S12 manager/deployer copies.
