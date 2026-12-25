# ROLLBACK_PLAN.md — Backup and Restoration (S03)

> Backup verified 2026-12-25 22:39 CST on `master`. Script:
> `scripts/s03_backup.sh`. Output on master:
> `/local_opt/vllm-backup-v5/20261225T223922/` (mode 0700, root only).
> Secrets stay on the host; nothing from this directory is committed to Git.

## What is backed up (verified present and readable)

| Artifact | Content | Verified |
|---|---|---|
| `master_config.tgz` | `/etc/nginx/nginx.conf`, `/etc/nginx/conf.d/vllm-gateway.conf`, `/local_opt/lab-vllm-gateway/config/*` (gateway_config.json, students_tokens.json + .bak), `/usr/local/sbin/vllm_qwen35b_watchdog.sh`, `/etc/logrotate.d` | extract + `diff -q` against live files → identical for all four key files |
| `nginx_full_dump.txt` | `nginx -T` full resolved config (14 046 B) | written |
| `master_crontab.txt` | `crontab -l` (watchdog `*/2 * * * *` + cluster housekeeping) | written (1495 B) |
| `master_systemd_units.txt` | systemd unit listing | written |
| `master_repo.bundle` | `git bundle --all` of `/home/vLLM_installation_dgx_v22` (all branches) | `git bundle verify` OK |
| `master_repo_head.txt` / `_status.txt` | HEAD hash (`abcad20` at backup) and clean status | written |
| `node13_manifest.txt` | arch/kernel, both launch scripts, python 3.12.3, vllm 0.27.2.dev0+g6e448d0ea, torch 2.13.0+cu130, transformers 5.17.0, model dirs, no systemd unit | written (3593 B) |
| `node13_service.tgz` | `/local_opt/vllm-service-qwen38-v0271/{bin,hosts}` and `.../vllm-service-qwen35b/hosts/node13/bin` | 6 809 589 B |
| `SHA256SUMS` | sha256 of every file above | `sha256sum -c` → `CHECKSUM_OK` |
| Restore check | extracted `master_config.tgz` into an isolated `mktemp -d`, diffed against live, parsed `students_tokens.json` (`RESTORE_JSON_OK students=20`), verified the backed-up nginx conf is readable (5431 B) and the bundle verifies | PASS |

## Restore procedures

### A. Configuration rollback on master (no student-side change)

```bash
# on master, as root
B=/local_opt/vllm-backup-v5/20261225T223922
T=$(mktemp -d) && tar -xzf "$B/master_config.tgz" -C "$T"
install -m 644 "$T/etc/nginx/conf.d/vllm-gateway.conf" /etc/nginx/conf.d/vllm-gateway.conf
install -m 600 "$T/local_opt/lab-vllm-gateway/config/gateway_config.json" /local_opt/lab-vllm-gateway/config/gateway_config.json
install -m 600 "$T/local_opt/lab-vllm-gateway/config/students_tokens.json" /local_opt/lab-vllm-gateway/config/students_tokens.json
install -m 755 "$T/usr/local/sbin/vllm_qwen35b_watchdog.sh" /usr/local/sbin/vllm_qwen35b_watchdog.sh
nginx -t && systemctl reload nginx
bash /home/vLLM_installation_dgx_v22/tests/api_contract_check.sh   # must be 11/11 PASS
rm -rf "$T"
```

Cron: `crontab "$B/master_crontab.txt"` (only if the cron file was changed).

### B. Repository rollback

```bash
cd /home/vLLM_installation_dgx_v22
git fetch /local_opt/vllm-backup-v5/20261225T223922/master_repo.bundle
git checkout <master_repo_head.txt value>   # abcad20 at backup time
```

### C. Backend rollback (`node13`)

```bash
# on node13, as root
tar -xzf node13_service.tgz -C /    # restores the launch scripts / service hosts tree
# restart the backend from the verified launch path (see OPERATIONS.md):
cd /home/vLLM_installation_dgx_v22 && bash ./deploy_qwen38_27b_dflash2.sh --deploy
```

### D. Rollback triggers

Automatic rollback (per DEPLOYMENT_STANDARD.md §25) if any of:
`nginx -t` fails after a change, `tests/api_contract_check.sh` fails,
`mel_llm` missing from `/v1/models`, existing student token rejected,
watchdog cannot restart the backend within 20 min, or a change produces
OOM/restarts outside the validated envelope.

## Known limits of this backup (recorded honestly)

- Backups live on the same host (`/local_opt` on master's `/`, 39 GiB free).
  A disk or host loss is **not** covered; off-host copy is required for that
  (documented in DISASTER_RECOVERY.md, to be written in S21; still open).
- Backend model weights (~tens of GB) and the Python venv are **not** copied;
  they are reproducible from `install_vllm-v022.sh --profile qwen38-v0271`
  and the model repositories recorded in INVENTORY.md / UPSTREAM_RESEARCH.md.
- The backup was validated by extraction and diff, not by an actual full
  restore (which would require a maintenance window).
- A single DGX Spark is a single point of failure; no hardware HA exists.
