#!/usr/bin/env bash
# S05 acceptance: stage-runner behaviour (order, missing tests, failure, invalidation, resume).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RUNNER="$ROOT/scripts/stage-runner"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
WT=$(cygpath -m "$T" 2>/dev/null || echo "$T")
export STAGE_STATE="$WT/TASK_STATE.json" STAGE_MANIFEST="$WT/stage_manifest.json" STAGE_EVIDENCE="$WT/evidence" STAGE_RUNNER_NO_LOCK=1

printf '#!/usr/bin/env bash\necho pass-test\nexit 0\n' > "$T/_pass.sh"
printf '#!/usr/bin/env bash\necho failing-on-purpose\nexit 7\n' > "$T/_fail.sh"
chmod +x "$T/_pass.sh" "$T/_fail.sh"

mkstate() { python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys
st={"stages":{f"S{i:02d}":{"status":"PENDING","attempt":0} for i in range(4)}}
json.dump(st,open(sys.argv[1],"w"),indent=1)
PY
}
mkmanifest() { python3 - "$WT/stage_manifest.json" "$1" <<'PY'
import json,sys
tests=sys.argv[2].split(",") if sys.argv[2] else []
deps={"S00":[],"S01":["S00"],"S02":["S01"],"S03":["S02"]}
m={"stages":{k:{"deps":deps[k],"tests":(tests if k=="S01" else [])} for k in deps}}
json.dump(m,open(sys.argv[1],"w"),indent=1)
PY
}
stateof() { python3 -c "import json,sys;print(json.load(open(r'$WT/TASK_STATE.json'))['stages']['$1']['status'])"; }
run() { set +e; OUT=$("$RUNNER" "$@" 2>&1); RC=$?; set -e; }

# 1) out-of-order execution is rejected
mkmanifest "$T/_pass.sh"; mkstate
run run S01
[ "$RC" = 4 ] || { echo "FAIL: out-of-order not rejected (rc=$RC): $OUT"; exit 1; }
[ "$(stateof S01)" = PENDING ] || { echo "FAIL: state changed on refused run"; exit 1; }
echo "ok out-of-order rejected"

# 2) missing mandatory tests are rejected
mkmanifest ""; mkstate
python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["stages"]["S00"]["status"]="PASS"; json.dump(d,open(p,"w"))
PY
run run S01
[ "$RC" = 5 ] || { echo "FAIL: missing tests not rejected (rc=$RC): $OUT"; exit 1; }
echo "ok missing mandatory tests rejected"

# 3) failing test -> FAIL recorded, exit non-zero, evidence written
mkmanifest "$T/_fail.sh"; mkstate
python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["stages"]["S00"]["status"]="PASS"; json.dump(d,open(p,"w"))
PY
run run S01
[ "$RC" != 0 ] || { echo "FAIL: failing test reported success"; exit 1; }
[ "$(stateof S01)" = FAIL ] || { echo "FAIL: state is $(stateof S01), expected FAIL"; exit 1; }
ls "$WT/evidence/S01/"evidence-*.json >/dev/null 2>&1 || { echo "FAIL: no evidence written"; exit 1; }
echo "ok failed test recorded as FAIL"

# 4) passing test -> PASS + evidence
mkmanifest "$T/_pass.sh"; mkstate
python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["stages"]["S00"]["status"]="PASS"; json.dump(d,open(p,"w"))
PY
run run S01
[ "$RC" = 0 ] && [ "$(stateof S01)" = PASS ] || { echo "FAIL: passing test not PASS: $OUT"; exit 1; }
echo "ok passing test recorded as PASS"

# 5) invalidate marks the stage and its dependents (dependents must have a result to invalidate)
python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["stages"]["S02"]["status"]="PASS"; d["stages"]["S03"]["status"]="PASS"; json.dump(d,open(p,"w"))
PY
run invalidate S01 "selftest"
[ "$(stateof S00)" = PASS ] && [ "$(stateof S01)" = INVALIDATED ] || { echo "FAIL: invalidate wrong: $OUT"; exit 1; }
[ "$(stateof S02)" = INVALIDATED ] && [ "$(stateof S03)" = INVALIDATED ] || { echo "FAIL: dependents not invalidated: $OUT"; exit 1; }
echo "ok dependency invalidation"

# 6) resume reports interrupted stage
python3 - "$WT/TASK_STATE.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["stages"]["S02"]["status"]="RUNNING"; json.dump(d,open(p,"w"))
PY
run resume
echo "$OUT" | grep -q S02 || { echo "FAIL: resume did not report S02: $OUT"; exit 1; }
echo "ok resume reporting"

echo "S05_RUNNER_SELFTEST PASS"
