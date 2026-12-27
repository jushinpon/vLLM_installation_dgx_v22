# ROLLBACK VALIDATION REPORT

## Backups (verified)
1. `/local_opt/vllm-backup-v5/20261225T223922` — `sha256sum -c SHA256SUMS`: **PASS** (all OK).
2. `/local_opt/vllm-backup-v5/golden_baseline_20261227T163413` — `sha256sum -c SHA256SUMS`: **PASS** (all OK). Contents include gateway_config.json, vllm-gateway.conf, launch script, vllm-mel.service, watchdog script/cron, api_contract_check.sh, weights_sha256.txt, soak evidence.

## Restore-to-temp
- Golden backup copied to temp dir and `sha256sum -c` PASS (no prod touch).

## Live rollback drill
- NOT EXECUTED (would interrupt production; no maintenance window). Required before S7 production cutover of any new candidate.

## How to rollback (Golden Baseline)
1. Confirm backup SHA256SUMS pass.
2. Restore gateway/service/launch/watchdog files from golden backup (or 20261225 backup) to original paths.
3. `systemctl daemon-reload && systemctl restart vllm-mel.service` (node13) and reload nginx (master) as needed.
4. Run `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` -> expect 11/11.
5. Verify `/v1/models` returns `mel_llm` and a real student chat returns 200.
6. Confirm watchdog resumes PROBE_OK.

Reference: `ROLLBACK_PLAN.md` (V5).
