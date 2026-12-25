# STAGE_GATED_TDD.md — Executable Stage Methodology (V5.0)

> Companion to `DEPLOYMENT_STANDARD.md`. This file defines how work is
> sequenced and proven; it does not replace the standard.

## 1. Sequence

Stages run strictly in order: S00 → S21. A stage may start only when every
predecessor is `PASS` for the current configuration fingerprint.

| Stage | Objective | Predecessor |
|---|---|---|
| S00 | Repository and runtime inventory | — |
| S01 | API contract and Nginx protection | S00 |
| S02 | Existing performance and OOM baseline | S01 |
| S03 | Backup and rollback validation | S02 |
| S04 | Current upstream research | S03 |
| S05 | Specification, tickets and TDD design | S04 |
| S06 | Native vLLM installation | S05 |
| S07 | Candidate model deployment | S06 |
| S08 | Memory budget and vLLM optimization | S07 |
| S09 | Bifrost integration | S08 |
| S10 | Existing Nginx integration | S09 |
| S11 | Adaptive admission and OOM prevention | S10 |
| S12 | Watchdog and service supervision | S11 |
| S13 | Perl and Bash management integration | S12 |
| S14 | Comprehensive performance benchmarking | S13 |
| S15 | Ten-student stress testing | S14 |
| S16 | Long-duration soak testing (min 24 h, preferred 72 h) | S15 |
| S17 | Full regression, security and recovery testing | S16 |
| S18 | Code review and corrective implementation | S17 |
| S19 | Controlled production cutover | S18 |
| S20 | Final production verification | S19 |
| S21 | Documentation, retrospective and Git release | S20 |

## 2. Stage states (`TASK_STATE.json`)

`PENDING` → `READY` → `RUNNING` → `TESTING` → (`DEBUGGING`) → `PASS` | `FAIL` |
`BLOCKED` | `INVALIDATED` | `ROLLED_BACK`.

Only `PASS` admits the dependent stage. State updates are atomic (write temp,
fsync, rename) and guarded by a lock so two agents cannot run the same stage.

## 3. TDD / ATDD loop

1. **RED** — write the executable acceptance test for the stage behaviour and
   record its failing output (never break production to get RED; use isolated
   listeners, dry-run modes, or synthetic fixtures).
2. **GREEN** — minimum compatible change; run the test; fix until it passes.
3. **REFACTOR** — reuse existing Perl/Bash, remove duplication, rerun affected
   regression tests.
4. **VERIFY** — run the whole stage acceptance suite, store JSON evidence.
5. **CHECKPOINT** — commit, update `TASK_STATE.json`, record the configuration
   fingerprint and next eligible stage.

Discovery/research stages (S00, S01, S02, S04) use inventory assertions,
artifact existence checks and recorded command output instead of artificial
RED tests.

## 4. Evidence format

Each mandatory test writes `evidence/<stage>/<test-id>.json`:

```json
{
  "test_id": "S00-HW-01",
  "stage": "S00",
  "command": "<exact command>",
  "expected": "...",
  "actual": "...",
  "exit_code": 0,
  "started_at": "ISO-8601",
  "ended_at": "ISO-8601",
  "duration_s": 1.2,
  "git_commit": "abcad20",
  "config_fingerprint": "<sha256 of sanitized runtime manifest>",
  "versions": {"vllm": "...", "torch": "...", "driver": "..."},
  "sanitized_log": "...",
  "result": "PASS"
}
```

A Markdown sentence, a chat message, or a plan is never evidence of PASS.
Evidence is invalid once the tested configuration fingerprint changes.

## 5. Stage runner

`scripts/stage-runner` (in this repo) is the executor/verifier:

```
./scripts/stage-runner status            # show stage table from TASK_STATE.json
./scripts/stage-runner run S06           # validate prerequisites, run tests, write evidence
./scripts/stage-runner verify S06        # re-run mandatory tests for the recorded fingerprint
./scripts/stage-runner resume            # reconcile interrupted RUNNING/TESTING stage
./scripts/stage-runner run-next          # run the first READY stage
./scripts/stage-runner invalidate S08    # mark S08 and dependents INVALIDATED
./scripts/stage-runner fingerprint       # recompute runtime configuration fingerprint
```

The runner enforces order, rejects missing/failed mandatory tests, and refuses
duplicate concurrent execution via `flock`. It does not perform AI debugging;
the agent investigates and fixes failures, the runner records the outcome.

## 6. Failure handling

On FAIL: stop dependent stages, keep evidence, classify the failure, check
historical solutions (`TROUBLESHOOTING.md`, `OOM_PREVENTION.md`,
`UPSTREAM_RESEARCH.md`), add a regression test, fix, rerun the failed test and
the affected suite, then recheckpoint. Bounded retries only — never re-run an
unchanged failing operation in a loop, never weaken a test to obtain PASS.

If a correction changes an earlier stage's configuration, mark that stage and
its dependents `INVALIDATED` and revalidate them before continuing.

## 7. Human intervention

Only for genuine blockers: missing credentials/permissions, hardware failure,
exhausted quota, spend outside the approved budget, actions outside the
authorized maintenance scope, irreversible operations without recovery, or
inability to preserve student compatibility. Deliver one consolidated blocker
report with evidence and the minimum required human action.
