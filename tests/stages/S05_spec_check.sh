#!/usr/bin/env bash
# S05 acceptance: specification + ticket + runner artifacts present and wired.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fail=0
need=(SPEC.md DEPLOYMENT_STANDARD.md STAGE_GATED_TDD.md AGENTS.md IDEA.md INVENTORY.md API_CONTRACT.md BASELINE_BENCHMARK.md ROLLBACK_PLAN.md UPSTREAM_RESEARCH.md TASK_STATE.json stage_manifest.json scripts/stage-runner tests/api_contract_check.sh)
for f in "${need[@]}"; do
  [ -s "$ROOT/$f" ] || { echo "MISSING or empty: $f"; fail=1; }
done
WROOT="$(cd "$ROOT" && (pwd -W 2>/dev/null || pwd))"
python3 - "$WROOT" <<'PY' || fail=1
import json,sys,re
root=sys.argv[1]
m=json.load(open(root+"/stage_manifest.json"))
st=json.load(open(root+"/TASK_STATE.json"))
spec=open(root+"/SPEC.md").read()
sids=[f"S{i:02d}" for i in range(22)]
assert sorted(m["stages"])==sids, "manifest must have S00..S21"
assert sorted(st["stages"])==sids, "state must have S00..S21"
# every P0/P1 keyword from the plan must be traceable in SPEC.md
need=["zero","mel_llm","permission.json","nginx","watchdog","soak","320","560","Bifrost","systemd","OOM","rollback","ten"]
missing=[k for k in need if k.lower() not in spec.lower()]
assert not missing, f"SPEC.md missing required topics: {missing}"
print("S05 spec check OK", len(spec), "bytes")
PY
[ "$fail" = 0 ] && echo "S05_SPEC_CHECK PASS"
