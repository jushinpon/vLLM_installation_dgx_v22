# MANAGEMENT.md — administrative surface (S13)

All commands run on **master** in `/home/vLLM_installation_dgx_v22` unless noted.

## Manager (`manage_lab_vllm_nginx_from_master_v022_qwen35b.pl`)

Actions: `show|status`, `apply-all`, `restart-all`, `stop-all`,
`backend-start|restart|stop|status|smoke`, `force-kill-backend`, `master-cleanup`,
`install-watchdog|uninstall-watchdog`,
`gateway-setup|start|stop|restart|reload|status`,
`add-student`, `remove-student`, `set-student-limits`, `list-students`.

**Defaults (updated 2026-12-26, Qwen4 profile):**

```
--model-id=/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8
--served-model-name=mel_llm
--gpu-memory-utilization=0.75 --max-model-len=560000
--max-num-seqs=10 --max-num-batched-tokens=16384
--reasoning-parser=qwen4 --tool-call-parser=qwen4 --kv-cache-dtype=fp8
--language-model-only ; cleared: default-chat-template-kwargs, limit-mm-per-prompt,
speculative-*, performance-mode, optimization-level
```

`backend-start` / `backend-restart` set `/var/lib/vllm_qwen35b_watchdog/maintenance`
for the duration (watchdog skips probes) and clear it at the end.

## Gateway (`deploy_nginx_gateway_v022_qwen35b.pl`)

`setup|install`, `start|stop|restart|reload`, `generate`, `status`,
`add-student --student-id=ID [--token=..] [--allow-ip=IP] [--rpm-limit=N] [--max-concurrent=N]`,
`remove-student --student-id=ID`, `set-student-limits --student-id=ID [--rpm-limit=N] [--max-concurrent=N] [--allow-ip=IP] [--clear-student-limits]`,
`list-students`. **Tokens are printed masked (`***<last4>`)**; the generated token is shown once at `add-student`.

## Backend (node13, local)

`deploy_vllm4dgx_v022_qwen35b.pl start|stop|restart|status|smoke|help` —
uses `systemctl restart vllm-mel.service` when the unit exists (systemd unit:
`vllm-mel.service`, enabled, Restart=no), else the nohup launcher.
`deploy_qwen4_35b_a3b.sh [--deploy|--watchdog|--all]` (env `MAX_MODEL_LEN`, `GPU_MEM_UTIL`, `MAX_NUM_SEQS`).
`download_model_on_backend_v022_qwen35b.pl help` / args.
`capture_vllm_forensics_v022.sh --incident-id=ID` → `/local_opt/vllm-service-qwen35b/hosts/node13/forensics/ID`.

## Others

- Benchmark: `benchmark_vllm_token_rate_v022_qwen35b.pl --target=master --runs=N --max-tokens=M` (env LAB_VLLM_API_KEY).
- Watchdog: `/usr/local/sbin/vllm_qwen35b_watchdog.sh` (cron every 2 min), `SUPERVISION.md`.
- Bifrost: `systemctl restart|status bifrost` (master, 127.0.0.1:8081); gate: `systemctl ... admission-gate` (127.0.0.1:8009).
- Config: `/local_opt/lab-vllm-gateway/config/gateway_config.json` (topology: backend_host/port, gateway_port, public_model),
  `students_tokens.json` — both 0600.
- Backup: `/local_opt/vllm-backup-v5/20261225T223922/` (SHA256SUMS valid); `ROLLBACK_PLAN.md`.
- Documentation synced to `/home/vLLM_installation_dgx_v22/*.md`.
