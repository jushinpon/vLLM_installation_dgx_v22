# Stage 06 — Production Qualification and Final Soak — stage_plan.md
Status: BLOCKED (72h soak + candidate qualification not possible in-session)
Date: 2026-12-27

## Blocker
- S6 requires >=72h final soak on selected candidate. Calendar time cannot be compressed.
- No candidate other than A0 passed S2-S5 runtime gates.
- A0 (current production) has 24.17h soak PASS (S0) but not 72h.

## Hard-gate evaluation (A0 / current production)
- API/API Key/Alias/Permission compatibility: PASS (S0 AT05/AT06, contract 11/11).
- Unexpected OOM/Crash/Fatal GPU/Cross-user leak: PASS in 24.17h window (S0).
- Rollback backup integrity: PASS (S0 AT09/AT10). Live rollback drill: NOT EXECUTED.
- Scientific quality/Tool calling: PASS on probes (S0 AT07); full non-inferiority suite not run.
- 72h soak: FAIL/NOT MET (only 24.17h).

## Decision
A0 remains certified Golden Baseline (S0 PASS). No promotion of any new candidate. Production unchanged.
