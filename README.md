# DGX Spark (GB10) Qwen4 serving — cluster195 deployment

> **Current production (2026-12-28):** `Qwen4-35B-A3B-FP8` served as `mel_llm`
> on node13, vLLM 0.36.1 (v0.36.0 line) behind nginx on the master (`:9000`).
> Active profile = **A2** (`--spec-method qwen4_exp_mtp --spec-tokens 1`),
> `--max-model-len 320000`, multimodal (vision) enabled.
> Deploy with `bash deploy_qwen4_35b_a3b.sh --all`.
> Older profiles (Qwen3.6, Qwen3.8-27B NVFP4 / DFlash2) are historical only.

```text
student / Hermes -> nginx on master :9000 -> vLLM on node13 :8000
```

Branch note: the current deployment (Qwen4) lives on **`v5-stage-gated`**;
`main` still holds the older Qwen3.6/Qwen3.8 history. Clone with
`git checkout v5-stage-gated`.

The model alias is `mel_llm` (never renamed). Several scripts and the watchdog
keep the historical `qwen35b` suffix for cron compatibility; the suffix does
not identify the model. The vLLM runtime directory is still named
`vllm-install-qwen38-v0271` (historical path, reused for Qwen4).

## Read first (order matters)

| Document | What it is |
|---|---|
| `AGENTS.md` | Rules for any agent working on this repo/cluster (read before changing anything) |
| `PRODUCTION_CONFIGURATION.md` | Exact live launch flags, memory/KV measurements, backups, rollback, client notes |
| `DECISIONS.md` | ADR-0001…0014: why A2, why 320K, why multimodal, why Bifrost is deferred |
| `REDEPLOY_NEW_MACHINE.md` | End-to-end runbook to rebuild the whole stack on a new master+backend |
| `IDEAS.md` | Non-negotiable constraints (no API-URL/key/alias/permission changes, no secrets in git, no unapproved precision downgrade, …) |
| `FINAL_SETTINGS_REPORT.md`, `BENCHMARK_COMPARISON.md`, `HANDOFF_FP8.md` | Measured S2 results (A0/A2/A3/A4), comparison tables, session handoff |
| `reports/stage_00…07/` | Stage gates, raw logs, `weights_sha256.txt`, baseline manifests |
| `DEPLOYMENT_STANDARD.md`, `SPEC.md`, `API_CONTRACT.md`, `PROTECTED_SCOPE.md`, `VERIFICATION_PLAN.md`, `REQUIREMENTS_TRACEABILITY.md` | Standards, spec and traceability |

## Current production profile

| Setting | Value |
|---|---|
| Served alias / backend | `mel_llm`; `node13:8000` (systemd `vllm-mel.service`, `Restart=no`) |
| Model weights | `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8` (FP8 block-wise, 33 safetensors, 58.7 GiB, native context 1,048,576) |
| vLLM runtime | `0.36.1.dev0+g770a0d5ea.d20261225` (editable source of tag `v0.36.0`, commit `770a0d5eab`; torch 2.14.0+cu130, torchvision 0.29.1, flashinfer 0.7.6.post1, triton 3.8.0) |
| `gpu-memory-utilization` | `0.75` |
| `max-model-len` | `320000` (owner decision ADR-0013; native limit 1,048,576) |
| `max-num-batched-tokens` / `max-num-seqs` | `16384` / `10` |
| `kv-cache-dtype` | `fp8` + `--enable-prefix-caching --enable-chunked-prefill` |
| MoE / parsers | `--moe-backend triton`, `--reasoning-parser qwen4`, `--tool-call-parser qwen4 --enable-auto-tool-choice` |
| Speculative decoding (A2) | `--spec-method qwen4_exp_mtp --spec-tokens 1` (vLLM logs a warning that this method is renamed to `mtp`; draft is text-only) |
| Multimodal | `--no-language-model-only --limit-mm-per-prompt '{"image":8}'` (vision warmup `qwen_vl_triton_warmup`; up to 8 images per prompt) |
| Thinking | off by default via client (`chat_template_kwargs.enable_thinking=false`); reasoning parser returns `reasoning` field when thinking is on |

Measured at startup (A2, production, 2026-12-28): model load **37.4 GiB**
(includes vision tower), available KV 29.68 GiB → **2,258,934 tokens**,
max concurrency **7.06×** for 320,000-token requests. Readiness takes about
3.5–4 min (FlashInfer autotune + vision warmup + KV sizing).
`reports/stage_02/raw_logs/` keeps the raw evidence.

Measured performance (same harness, GB10):

- c=1 decode median **51.7–52.4 tok/s** (A2 with/without vision) vs **38.25** for A0 (no MTP) → **+35%**
- c=1 TTFT p50 ~0.13 s; aggregate c=10 figures are noisy across repeats (190–240), no ranking claim
- 2 h soaks for A2/A3/A4: 120 samples each, 0 health/chat failures, 0 OOM; API contract 11/11 PASS

## Architecture

```
                       ┌─────────────┐
  student / Hermes ──▶ │   nginx     │  :9000 (master)
                       │  (master)   │  bearer token -> student_id (sha256 map),
                       └──────┬──────┘  limit_req 60 r/min, limit_conn 4 (2/4/6 tiers)
                              │ proxy_pass
                              ▼
                       ┌─────────────────┐
                       │  mel-normalizer │  master 127.0.0.1:8010 (systemd mel-normalizer.service)
                       │  (reasoning     │  maps OpenAI reasoning_effort values + resolves
                       │   shim)         │  enable_thinking conflicts; forwards everything else
                       └────────┬────────┘
                                ▼
                       ┌─────────────┐
                       │  vLLM V1    │  node13 :8000 (systemd vllm-mel.service)
                       │  :8000      │  A2: MTP-1, 320K, FP8 KV, vision on
                       └─────────────┘
   master cron: /usr/local/sbin/vllm_qwen35b_watchdog.sh every 2 min (probe :9000 + backend; 3 fails -> restart)
```

- **nginx** is the only student-facing auth/limit layer; tokens are sha256-hashed in the map, raw tokens live in `/local_opt/lab-vllm-gateway/config/students_tokens.json` (0600, never committed).
- **mel-normalizer** (master, `127.0.0.1:8010`, systemd `mel-normalizer.service`, source `scripts/gateway/mel_reasoning_normalizer.py`, installed by `scripts/gateway/install_reasoning_normalizer.sh`, revert with `--revert`) normalizes `reasoning_effort` (`minimal->low`, `medium->high`, `max->xhigh`, `off->none`; unknown values dropped) and resolves `enable_thinking` vs `reasoning_effort` conflicts (enable_thinking wins). nginx upstream is set by `upstream_host`/`upstream_port` in `gateway_config.json`; the shim forwards everything else unchanged (SSE streaming, tools, images, errors).
- **vLLM** is reached only from the master (candidate Bifrost path on `:8008`/`:8009`/`:8081` exists but is **not** in the production path — ADR-0004).
- **Watchdog** is the only automatic restart authority; a maintenance marker suppresses it during planned restarts.

## Quick reference

| Component | Host | Port | Path |
|---|---|---|---|
| Gateway (nginx) | master | 9000 | `/etc/nginx/conf.d/vllm-gateway.conf` |
| Gateway config / tokens | master | — | `/local_opt/lab-vllm-gateway/config/{gateway_config.json,students_tokens.json}` |
| Backend service stack | node13 | 8000 | `/local_opt/vllm-service-qwen35b/` (launcher in `bin/`, logs in `hosts/node13/logs/`) |
| vLLM runtime | node13 | — | `/local_opt/vllm-install-qwen38-v0271/` (venv `.vllm/`, source `vllm/`) |
| Model weights | node13 | — | `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8/` |
| Watchdog | master | — | `/usr/local/sbin/vllm_qwen35b_watchdog.sh`, cron `/etc/cron.d/vllm_qwen35b_watchdog`, state `/var/lib/vllm_qwen35b_watchdog/` |
| Repo (deployment copy) | master | — | `/home/vLLM_installation_dgx_v22/` (must stay byte-identical to this repository) |

## Repository contents

Current chain (use these):

| File | Role |
|---|---|
| `deploy_qwen4_35b_a3b.sh` | Production entry point (`--deploy`, `--watchdog`, `--all`, `--backend-host`). Defaults: 320000, MTP-1, gpu 0.75, multimodal args |
| `manage_lab_vllm_nginx_from_master_v022_qwen35b.pl` | Orchestrator on master (backend restart, watchdog install, nginx setup, student management, status) |
| `deploy_vllm4dgx_v022_qwen35b.pl` | Backend deployer (writes node13 launcher + `vllm-mel.service`, smoke test) |
| `deploy_nginx_gateway_v022_qwen35b.pl` | Installs nginx if needed and generates `vllm-gateway.conf` from tokens/config |
| `install_vllm-v022.sh` | vLLM runtime installer; use `--profile qwen4-v036` |
| `download_model_on_backend_v022_qwen35b.pl` | HF downloader on the backend (no Qwen4 preset; pass `--repo-id`/`--dest-dir`) |
| `tests/api_contract_check.sh` | 11-check API contract gate (run on master; never prints tokens) |
| `scripts/benchmark/{bench_candidate.py,probes.py}` | Concurrency benchmark; correctness probes (raw endpoint, no auth) |
| `scripts/monitoring/soak_candidate.py` | Light soak sampler (`--base`, `--out`, `--duration-h`, `--interval`) |
| `scripts/deployment/` | One-off deployment/maintenance helpers used during S2/A2/multimodal rollout |
| `configs/vllm_fp8/{production,candidates}/` | Saved production launcher snapshot and candidate launch scripts |
| `reports/stage_00…07/` | Stage evidence, raw logs, `weights_sha256.txt` |

Legacy / historical — **do not use for current production**:
`README_dflash2.md`, `patches/vllm_dflash2_20261020.patch`, `patch_20260630/`,
`deploy_qwen38_27b_dflash2.sh`, `deploy_qwen38_27b_native_v0271.sh`,
`bootstrap_new_cluster_v022_qwen35b.sh` (Qwen3.6 bootstrap),
`configure_gateway_student_limits_20261020.sh`, `run_*_sweep.sh`, `Perl_gateway/`.

## Operations

```bash
cd /home/vLLM_installation_dgx_v22

# status / smoke
perl manage_lab_vllm_nginx_from_master_v022_qwen35b.pl status
perl manage_lab_vllm_nginx_from_master_v022_qwen35b.pl backend-smoke
curl -s http://127.0.0.1:9000/healthz

# deploy (only via the repo pipeline — never edit node13's launcher by hand)
bash deploy_qwen4_35b_a3b.sh --all

# contract gate (11 checks; reads a student token from the protected file)
bash tests/api_contract_check.sh

# watchdog
tail -20 /var/log/vllm_qwen35b_watchdog.log        # expect PROBE_OK
touch /var/lib/vllm_qwen35b_watchdog/maintenance  # silence during manual work
rm -f /var/lib/vllm_qwen35b_watchdog/maintenance  # re-arm
```

After a host reboot on node13:

```bash
cd /home/vLLM_installation_dgx_v22
bash deploy_qwen4_35b_a3b.sh --all
/usr/local/sbin/vllm_qwen35b_watchdog.sh
```

The last command should append `PROBE_OK` to `/var/log/vllm_qwen35b_watchdog.log`.

### Watchdog and planned restarts

`/usr/local/sbin/vllm_qwen35b_watchdog.sh` runs every two minutes from
`/etc/cron.d/vllm_qwen35b_watchdog`. It performs a real probe against `:9000`
(and checks the candidate components if present) and restarts the backend after
three consecutive failures, with a cooldown. Its restart profile is generated by
`install-watchdog` from the same arguments as the deployment, so it carries
`--max-model-len=320000 --spec-method=qwen4_exp_mtp --spec-tokens=1
--no-language-model-only --limit-mm-per-prompt '{"image":8}'`. Planned model
loads write the maintenance marker automatically so the watchdog cannot race
them. If node13 itself is unreachable, the watchdog only records the failure.

### Gateway limits and students

| Item | Default |
|---|---|
| `rpm_limit` | 60 requests/minute per student (burst 20) |
| `max_concurrent_per_student` | 4 (`limit_conn`; per-student overrides stored in `students_tokens.json`, e.g. 6) |
| timeouts | client 300 s, downstream 600 s, hard 900 s |
| request body cap | 100 MB (`client_max_body_size`) |

```bash
perl deploy_nginx_gateway_v022_qwen35b.pl list-students
perl manage_lab_vllm_nginx_from_master_v022_qwen35b.pl add-student --student-id=ID   # prints a new token once
perl deploy_nginx_gateway_v022_qwen35b.pl set-student-limits --student-id=ID --max-concurrent=6
perl deploy_nginx_gateway_v022_qwen35b.pl set-student-limits --student-id=ID --rpm-limit=120
```

### Client notes

- Alias is `mel_llm`; no client-side URL/key changes when the backend profile changes.
- `reasoning_effort`: through the gateway the OpenAI values are accepted -
  `minimal->low`, `medium->high`, `max->xhigh`, `off->none` are rewritten by the
  mel-normalizer; `none/low/high/xhigh` pass unchanged. When both
  `chat_template_kwargs.enable_thinking` and `reasoning_effort` are sent,
  enable_thinking wins (false -> effort none, true + effort none -> high).
  (Direct to node13:8000 without the shim, vLLM itself still accepts only
  `none|low|high|xhigh` and rejects conflicts with 400.)
- Images: send OpenAI-style `image_url` content parts; max 8 images per prompt.
- Sending vision tokens with `--language-model-only` (text-only) returns
  `400 At most 0 image(s) may be provided`.

## Validation before commit or deployment

```bash
perl -c manage_lab_vllm_nginx_from_master_v022_qwen35b.pl
perl -c deploy_vllm4dgx_v022_qwen35b.pl
perl -c deploy_nginx_gateway_v022_qwen35b.pl
bash -n deploy_qwen4_35b_a3b.sh
bash -n install_vllm-v022.sh
bash -n smoke_test_vllm_v022_qwen35b_a3b.sh
bash -n capture_vllm_forensics_v022.sh
bash -n tests/api_contract_check.sh
git diff --check
```

After deployment verify with the release gate runner (AGENTS.md "Definition of
stable", gates G1–G10):

```bash
cd /home/vLLM_installation_dgx_v22 && bash scripts/gateway/run_release_gates.sh
# expects: GATES: PASS=10 FAIL=0
```

Heavier sequence (low-traffic window; AGENTS.md T1–T7):

```bash
bash scripts/gateway/run_extended_tests.sh
#  client compat, error bodies(+429 burst), concurrency/abort/reload,
#  50K..300K context ladder + 4x100K concurrent, resilience drills, gates
python3 scripts/benchmark/soak_smoke.py --duration 600     # short mixed soak
```

Every 5 minutes on master `/etc/cron.d/vllm_gateway_synthetic` runs
`gateway_synthetic_probe.sh` (healthz, chat, medium effort, stream, 1 image) and
appends `SYNTHETIC_OK` or `FAIL ...` to `/var/log/vllm_gateway_synthetic.log`
(failures also to `/var/log/vllm_gateway_synthetic_failures.log`).
Do not run load tests while student requests are active.

## Security / what is never committed

Model weights, HF/API tokens, student tokens, private keys, logs, caches,
`/etc/nginx` and `/usr/local/sbin` generated files, and Bifrost secrets
(`/root/.bifrost_secrets`) are runtime artifacts and are never stored in GitHub.
Do not paste tokens or keys into reports, commits or logs.

For a fresh machine (new master + backend) follow `REDEPLOY_NEW_MACHINE.md`.
