#!/usr/bin/env bash
# S0-AT09 / AT10: create golden baseline backup (metadata + manifests + checksums) and
# verify a checksum-verified restore into a temp dir. No production mutation.
set -u
TS="${1:-$(date -u +%Y%m%dT%H%M%SZ)}"
DEST="/local_opt/vllm-backup-v5/golden_baseline_${TS}"
SRC="/home/vLLM_installation_dgx_v22/reports/stage_00"
mkdir -p "$DEST"
chmod 700 "$DEST"

# copy the S0 deliverables from the master checkout
for f in baseline_manifest.json baseline_benchmark.json baseline_soak_report.md \
         api_compatibility_contract.md rollback_manifest.json test_results.json; do
  [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DEST/$f" || echo "WARN missing $f"
done
[ -d "$SRC/raw_logs" ] && cp -a "$SRC/raw_logs" "$DEST/raw_logs" || echo "WARN missing raw_logs"

# current systemd unit + config snapshots (configs only, no secrets)
systemctl cat vllm-soak.service > "$DEST/master_vllm-soak.service.txt" 2>/dev/null || true
ssh node13 'systemctl cat vllm-mel.service' > "$DEST/node13_vllm-mel.service.txt" 2>/dev/null || true
nginx -T > "$DEST/master_nginx_dump.txt" 2>/dev/null || true
systemctl cat admission-gate.service bifrost.service > "$DEST/master_other_units.txt" 2>/dev/null || true
git -C /home/vLLM_installation_dgx_v22 rev-parse HEAD > "$DEST/master_repo_head.txt" 2>/dev/null || true
git -C /home/vLLM_installation_dgx_v22 status --short > "$DEST/master_repo_status.txt" 2>/dev/null || true

# node13-side snapshots (weights checksums, gpu, collect script output)
ssh node13 'cat /tmp/weights_sha256.txt 2>/dev/null' > "$DEST/node13_weights_sha256.txt" 2>/dev/null || true
ssh node13 'nvidia-smi --query-gpu=driver_version,name,memory.total,compute_cap --format=csv,noheader' > "$DEST/node13_gpu.txt" 2>/dev/null || true
ssh node13 'bash /tmp/_s0_collect_node13.sh 2>/dev/null | sed -n "1,200p"' > "$DEST/node13_baseline.txt" 2>/dev/null || true
# note: _s0_collect_node13.sh lives on master /tmp; ensure it exists on node13
ssh node13 'test -f /tmp/_s0_collect_node13.sh || echo WARN node13 collect script missing'

# checksum manifest (relative paths, excluding the checksum file itself)
cd "$DEST" && find . -maxdepth 2 -type f ! -name 'SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
echo "created: $DEST"
echo "files: $(find "$DEST" -type f | wc -l)"
echo "--- verification (restore-to-temp) ---"
TMP=$(mktemp -d /tmp/golden_restore.XXXXXX)
cp -a "$DEST"/. "$TMP"/
if ( cd "$TMP" && sha256sum -c SHA256SUMS --quiet ); then echo "RESTORE_VERIFY: PASS (all checksums OK in $TMP)"; else echo "RESTORE_VERIFY: FAIL"; fi
echo "TMP: $TMP"
rm -rf "$TMP"
echo "--- backup dir listing ---"
ls -la "$DEST"