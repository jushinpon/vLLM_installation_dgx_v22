# RETROSPECTIVE

## What went well
- Followed idea-to-delivery / stage-gated ATDD structure: IDEAS entry gate, governance files, per-stage plans/gates/reports, evidence paths.
- Real evidence only: S0 soak harvested from master, contract/tool/thinking/bench probed live, backup SHA256 verified, ego-lite browser used for S1 sources.
- Safety preserved: no production config/model/keys/alias/URL/permission change; no secret leakage; R5 artifacts rejected.

## What blocked completion of runtime stages
- Single DGX Spark GB10 (128GB unified) with production already consuming 93Gi: cannot A/B candidates or load SGLang without stopping prod. No maintenance window granted.

## What to do next (when maintenance window available)
1. Run S2 A2 (qwen4_exp_mtp) on isolated port: contract+tool+thinking+quality+bench+12h soak.
2. Run S3 SGLang pinned-image prototype (isolated port).
3. If any candidate passes S2-S4, run S5 fair matrix then S6 72h soak + live rollback drill.
4. Only then consider S7 cutover; otherwise keep A0.

## Process improvement
- Add a preflight "can load second model?" memory gate before S2.
- Add a fixed scientific regression prompt pack (30 cases) to `tests/regression/`.
- Schedule 72h soak as a calendar-gated cron-monitored job with auto-harvest.
