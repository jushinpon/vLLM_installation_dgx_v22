# Tickets (FP8 optimization)

## TKT-001 (S2) — vLLM isolated baseline+A/B harness
- Goal: reproducible benchmark on isolated candidate port (same weights) capturing TTFT/TPOT/total/tok/s/kv/mem for c=1,4,10.
- Accept: script + raw json + compare to S0 baseline; no prod change.

## TKT-002 (S2) — MTP qwen4_exp_mtp candidate
- Goal: run vLLM with `--spec-method qwen4_exp_mtp` on isolated port; validate load, contract, tool, thinking, quality, throughput.
- Accept: pass/fail report; reject on any correctness/contract regression.

## TKT-003 (S3) — SGLang FP8 prototype
- Goal: official SGLang image/cookbook on isolated port; OpenAI-compat + tool + thinking + 128K.
- Accept: contract-equivalent smoke + metrics; else UNSUPPORTED with evidence.

## TKT-004 (S4) — DFlash2/advanced (conditional)
- Goal: only if FP8-safe drafter+recipe verified; isolated test.
- Accept: correctness diff + no NaN/Inf + quality non-inferiority + >=S2.

## TKT-005 (S5) — Unified benchmark matrix
- Goal: run fair matrix (A0/A1/A2/A3/B1...) for candidates that passed gates.
- Accept: raw JSON/CSV + summary table.

## TKT-006 (S6/S7) — Final soak + delivery + rollback drill
- Goal: 72h soak on selected candidate, then controlled promotion with rollback drill.
- Accept: hard gates all PASS; rollback drill PASS; docs/manifests complete.
