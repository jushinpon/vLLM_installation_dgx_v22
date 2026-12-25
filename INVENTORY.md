# INVENTORY.md — Infrastructure Inventory (S00)

> Collected read-only on 2026-12-25 (CST, Asia/Taipei) by an automated agent
> over SSH: Windows → `cluster195-root` (`master`, 140.117.59.195) →
> `node13` (GB10 backend). Every value below is a command output; the command
> is shown so a future agent can re-verify. No production configuration was
> changed.

## 1. Topology (measured)

```
Students ── :9000 ──▶ master (cluster195, x86_64, CentOS 8.5)
                            nginx 1.14.1  (vllm-gateway.conf, SELinux enforcing)
                            Perl 5.26.3 management framework, cron watchdog
                              │ proxy_pass http://node13:8000
                              ▼
                        node13 (DGX Spark GB10, aarch64, Ubuntu 24.04.4)
                            vLLM 0.27.2.dev0+g6e448d0ea, Qwen3.8-27B-NVFP4 + DFlash2
                            no systemd unit, no local watchdog, no Bifrost
```

- Local mirror on the Windows workstation:
  `E:\Hermes_projects\temp_mirror_repos\vLLM_installation_dgx_v22`
  (branch `v5-stage-gated`, base `abcad20`).
- Production repo on `master` and on `node13`: `/home/vLLM_installation_dgx_v22`,
  both at `abcad20` (clean tree on `master`).

## 2. `master` — gateway host (measured)

| Item | Value | Command |
|---|---|---|
| Hostname / kernel | `master`, Linux 4.18.0-348.7.1.el8_5 x86_64 | `hostname; uname -a` |
| OS | CentOS Linux 8.5.2111 | `cat /etc/redhat-release` |
| CPU | Intel i9-9900K, 16 CPUs | `lscpu` |
| Memory | 31 GiB total, 20 GiB available | `free -g` |
| Disk | `/` 120 G, 82 G used (69 %), 39 G free; `/home` 2.9 T, 472 G free | `df -h` |
| nginx | 1.14.1, active, `nginx -t` OK, listening 0.0.0.0:9000 | `nginx -t; systemctl is-active nginx; ss -ltnp` |
| SELinux | Enforcing | `getenforce` |
| Perl | v5.26.3 | `perl -e 'print $^V'` |
| Python | 3.6.8 | `python3 --version` |
| Repo scripts | 21 `.pl`/`.sh` at repo root | `ls *.pl *.sh | wc -l` |
| Gateway config | `gateway_config.json` v191: gateway_host 0.0.0.0, gateway_port 9000, backend_host node13, backend_port 8000, public/backend model `mel_llm`, rewrite_model_name true, rpm_limit 60, max_concurrent_per_student 4, accept_backlog 256, max_children 96, request_hard_timeout 900, client_timeout 300, downstream_timeout 600, generated_at 2026-10-20 18:37:28 | `cat /local_opt/lab-vllm-gateway/config/gateway_config.json` |
| Student records | `students_tokens.json`: 20 students, all enabled; overrides: `dsh`, `hermes`, `jsp` max_concurrent 6; `vps` max_concurrent 2, rpm 120; `jsp` rpm 120 | Python inspection, tokens masked |
| nginx conf | `/etc/nginx/conf.d/vllm-gateway.conf` (5431 B, generated 2026-11-05 09:31): bearer-token→student `map`, `limit_req_zone` 60 r/m, `limit_conn_zone` 2/4/6, `/healthz`, `/metrics` (auth required), forensics log format (excludes Authorization and bodies) | `cat` (tokens redacted) |
| Watchdog | `/usr/local/sbin/vllm_qwen35b_watchdog.sh` (6737 B, 2026-10-20), cron `*/2 * * * *`, flock on `/run/vllm_qwen35b_watchdog.lock`, real `/v1/chat/completions` probe (`Reply exactly with: OK`), 3 failures → `perl manage_lab…pl backend-restart`, 900 s cooldown, 1500 s maintenance-marker age limit, forensics capture | `crontab -l`; script read |
| Watchdog state | `/var/lib/vllm_qwen35b_watchdog/` with 1626 forensics directories; log shows 6 `RESTART` events; most recent: 2026-12-25 06:30/06:36/06:42 probe timeouts → `RESTART_BEGIN` → `RESTART_OK` 06:46:24; probes OK since (22:22 `PROBE_OK elapsed_sec=0.35`) | `ls …/forensics | wc -l`; `grep -E 'RESTART|FAIL' /var/log/vllm_qwen35b_watchdog.log` |
| Kernel OOM | none on `master` | `dmesg | grep -i oom` (0) |

## 3. `node13` — DGX Spark GB10 backend (measured)

| Item | Value | Command |
|---|---|---|
| Hostname / kernel | `node13`, 6.17.0-1021-nvidia aarch64 | `uname -a` |
| OS | Ubuntu 24.04.4 LTS | `/etc/os-release` |
| CPU | 20 cores (nproc) | `nproc` |
| GPU | NVIDIA GB10, driver 580.159.03, CUDA 13.0 | `nvidia-smi` |
| GPU temp / util | 34 °C, 0 % at idle | `nvidia-smi` |
| Memory | 124,546 MiB total, 119,913 MiB used, 2,148 MiB free, **4,632 MiB available**; swap 16 G file (555 MiB used) | `free -m; swapon --show` |
| Disk | `/dev/nvme0n1p2` 916 G total, 403 G used (47 %), 467 G free | `df -h` |
| Uptime | 51 days (boot 2026-11-04 17:33), load 0.21 | `uptime` |
| Toolchain | gcc 13.3.0, CUDA toolkit `/usr/local/cuda-13.0` (nvcc), `uv` in `~/.local/bin` | `gcc --version; ls /usr/local/cuda*/bin/nvcc` |
| Python envs | `/local_opt/vllm-install-qwen38-v0271/` (current), `/local_opt/vllm-install/` (legacy), 3 dated `.bak.*` envs | `ls /local_opt` |
| vLLM | `0.27.2.dev0+g6e448d0ea.d20260923`; torch `2.13.0+cu130`; transformers `5.17.0` | `.vllm/bin/python -c "import vllm, torch, transformers"` |
| Running process | PID 4037986 (started 2026-12-25 ~06:42, etime 15:41 h at 22:24), `python -m vllm.entrypoints.openai.api_server …` | `ps -eo pid,etime,args` |
| Model dir | `/local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4`; draft `/local_opt/vllm-models/incoai-Qwen3.8-27B-DFlash2`; other models retained: Frozenlock-Qwen3.8-27B-int4-AutoRound, cyankiwi-Qwen3.6-27B-AWQ-INT4, nvidia-Llama-3.1-8B-Instruct-FP8, nvidia-Nemotron-3-Nano-Omni-30B-A3B-Reasoning-FP8, nvidia-Phi-4-reasoning-plus-FP8, nvidia-Qwen3-14B-FP8 | `ls /local_opt/vllm-models` |
| `GET :8000/v1/models` | `mel_llm`, max_model_len 131072 | `curl -s http://127.0.0.1:8000/v1/models` |
| Service supervision | **none** — no systemd unit for vLLM, no cron, no watchdog on `node13`; launch is a detached `python -m …` from `…/bin/launch_vllm_v022_qwen35b_node13.sh` (script on disk) | `systemctl list-units | grep -i vllm` (empty); `crontab -l` (none) |
| Gateway / gateway software on node13 | no Bifrost installed, no nginx | `ls /local_opt/bifrost*`; `which bifrost` |
| Kernel OOM since boot | 0 (`out of memory`/`oom-kill`/`killed process`) | `dmesg -T | grep -ci …` |
| Last log | `/local_opt/vllm-service-qwen38-v0271/logs/nvfp4_optimized.log` (2026-09-23), 44 KB; logs are stale/manual | `ls -la logs/` |

### 3.1 Launch coherence finding (open question for S05/S07)

Running command line (PID 4037986, full):

```
--model /local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4 --served-model-name mel_llm
--host 0.0.0.0 --port 8000 --tensor-parallel-size 1 --dtype auto
--gpu-memory-utilization 0.85 --max-model-len 131072 --max-num-batched-tokens 16384
--max-num-seqs 10 --kv-cache-dtype fp8 --default-chat-template-kwargs {"enable_thinking": false}
--limit-mm-per-prompt {"image":4} --trust-remote-code --enable-prefix-caching
--enable-chunked-prefill --moe-backend triton
--spec-method dflash --spec-model /local_opt/vllm-models/incoai-Qwen3.8-27B-DFlash2 --spec-tokens 7
--performance-mode throughput --optimization-level 2 --reasoning-parser qwen3
--enable-auto-tool-choice --tool-call-parser qwen3_coder
```

`launch_vllm_v022_qwen35b_node13.sh` on disk ends with
`--tool-call-parser qwen3_xml`, and the watchdog's `restart_backend()` passes
`--tool-call-parser=qwen3_coder`. The running process matches the watchdog
(and therefore the path used at 06:42 today). To be reconciled in S05.

## 4. Existing capability inventory (what already exists)

- Gateway: `deploy_nginx_gateway_v022_qwen35b.pl` — status, list-students,
  set-student-limits, (add/remove/rotate students per README), nginx config
  generation and reload.
- Orchestrator: `manage_lab_vllm_nginx_from_master_v022_qwen35b.pl` — status,
  backend-smoke, backend-restart, deployment, model switching.
- Backend: `deploy_vllm4dgx_v022_qwen35b.pl`, `install_vllm-v022.sh`
  (`--profile qwen38-v0271`, `--install-dir`), `download_model_on_backend_*.pl`.
- Benchmarks: `benchmark_vllm_token_rate_v022_qwen35b.pl`,
  `run_model_benchmarks.sh`, `run_vllm_sweep.sh`, `nemotron_param_sweep.sh`,
  `opencode_quality_ab.sh`, results CSV/logs in repo.
- Diagnostics: `capture_vllm_forensics_v022.sh`, `test_vllm_ps_*.pl`.
- Profiles: `deploy_qwen38_27b_dflash2.sh` (current prod),
  `deploy_qwen38_27b_native_v0271.sh` (alternative), `bootstrap_new_cluster_…
  .sh` (legacy, Qwen3.6 35B-A3B).
- Patch: `patches/vllm_dflash2_20261020.patch` + `vllm_dflash2_source/`.
- Docs: `README.md`, `README_dflash2.md`, `patch_20260630/` (legacy notes).

## 5. Findings and risks recorded at S00

1. **Secrets exposure in a management command** — `deploy_nginx_gateway_…
   .pl status` prints every student's full bearer token in plaintext. Observed
   2026-12-25. That output must not be stored in evidence or chat; masking is a
   security fix candidate for S13/S17.
2. **No supervision on the backend** — vLLM runs as a detached process with no
   systemd unit, so a `node13` reboot leaves it down until the watchdog's SSH
   restart or a manual run (README documents the manual step). Candidate for
   S12.
3. **Memory headroom is thin** — only ~4.6 GiB of 124.5 GiB is available at
   idle with the current 0.85 GPU utilisation. Any admission control must
   budget against this. Candidate for S08/S11.
4. **Unified memory accounting** — the GB10 reports no per-GPU memory in
   `nvidia-smi` (`Not Supported`), so KV-cache and pressure metrics must come
   from vLLM `/metrics` and `free -m`, not `nvidia-smi`.
5. **Master disk headroom** — `/` is 69 % used (39 G free). Backups and logs
   for S03 must respect that.
6. **Watchdog incident volume** — 1626 forensic directories on `master`
   accumulated since June; 6 logged restarts. Retention policy needed in S12
   (already prunes >60 days, evidently not enough).
7. **vLLM is observing heavy memory use at idle** (117 GiB used) with only
   the one request-serving process — consistent with 0.85 × 122 GiB weights +
   KV pool. S08 must measure real headroom, not infer it.
8. **Tool-call-parser drift** between on-disk launch script and the running
   process (see 3.1) — must be resolved before a reproducible reinstall (S06).

## 6. Access

- From Windows: `C:/Windows/System32/OpenSSH/ssh.exe cluster195-root` (key
  auth, BatchMode OK). From `master`, `ssh root@node13` works passwordless.
- No sudo prompt observed (root on both hosts).
- Passwords, tokens and keys are not recorded in this document.
