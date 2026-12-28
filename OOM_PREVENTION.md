# OOM_PREVENTION.md — three-layer protection on cluster195 + node13

Spec reference: DEPLOYMENT_STANDARD §17 (P0). Evidence: `evidence/S08/S08-acceptance.json`.

## Layer 0 — measured facts (GB10 unified memory, 124.5 GiB total)

- Weights resident: 35.46 GiB; KV cache: ~32 GiB (fp8); free device outside KV after warmup: ~24 GiB;
  host-visible available at idle: ~27.7 GiB (`free -m`).
- Historical OOM root cause (S00/S03 records): production ran `gpu-memory-utilization 0.85`
  with the 27B NVFP4 model + DFlash2 draft, leaving 4.1 GiB available at idle; concurrent
  long-context + draft activity exhausted it.
- The Qwen4 profile is chosen so that ~24 GiB never enters the KV pool
  (`gpu_memory_utilization 0.75`, upstream GB10 recipe value).

## Layer 1 — admission control (S11)

- nginx already enforces per-student `max_concurrent` (2/4/6) and `rpm_limit` (60/120) —
  preserved unchanged (students unaffected).
- S11 adds a bounded waiting queue + explicit overload response (HTTP 429/503 JSON)
  instead of unbounded growth; per-request reservation is token-aware
  (`prompt_tokens + max_tokens` against KV capacity 2.88M tokens).
- One student cannot monopolise: per-student concurrency ceiling + queue fairness.

## Layer 2 — vLLM memory parameters (S08, live)

```
--gpu-memory-utilization 0.75   (caps 91.22 GiB; keeps ~24 GiB out of KV)
--kv-cache-dtype fp8
--language-model-only           (OPTIONAL text-only mode; vision now enabled by default, +0.84 GiB model memory)
--max-model-len 560000          (validated; 5.15x concurrency at full ctx)
--max-num-seqs 10
--max-num-batched-tokens 16384
--trust-remote-code --enable-prefix-caching --enable-chunked-prefill --moe-backend triton
```

Change rule: any widening (gpu util > 0.75, max-num-seqs > 10, spec decoding) requires a
measured S14/S15 run with zero OOM and available ≥ 8 GiB at peak.

## Layer 3 — watchdog / supervision (S12)

- watchdog (cron, `/usr/local/sbin/vllm_qwen35b_watchdog.sh`, reinstalled 2026-12-26 for the
  Qwen4 profile) probes the public path every 2 min; 3 consecutive failures → restart via
  the manager (`deploy_qwen4_35b_a3b.sh` profile args); cooldown 900 s; maintenance marker
  1500 s respected; single recovery authority (flock `/run/vllm_qwen35b_watchdog.lock`).
- S12 upgrades: systemd unit for vLLM on node13 (reboot recovery), failure classification
  (busy/long-prefill vs real failure), forensics must actually capture backend state,
  single authority (no cron+systemd double restart).

## Invariant checks

- No CUDA OOM / Linux OOM-killer line in `dmesg`/journal since 2026-12-26 01:44 cutover: verified in S15/S16 soak.
- `free -m` available at idle ≥ 8 GiB (measured 27.7 GiB) — warn if < 8 GiB.
- Watchdog never restarts a busy-but-healthy instance (classification, S12).
