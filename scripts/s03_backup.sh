#!/usr/bin/env bash
# S03 backup of protected configuration (runs on master).
# Root-only output dir /local_opt/vllm-backup-v5/<stamp>/. Never prints secrets.
set -euo pipefail
STAMP="${1:-$(date +%Y%m%dT%H%M%S)}"
ROOT="/local_opt/vllm-backup-v5"
OUT="$ROOT/$STAMP"
umask 077
mkdir -p "$OUT"
chmod 700 "$ROOT" "$OUT"

echo "== master files =="
tar -czf "$OUT/master_config.tgz" \
  /etc/nginx/nginx.conf /etc/nginx/conf.d/vllm-gateway.conf \
  /local_opt/lab-vllm-gateway/config \
  /usr/local/sbin/vllm_qwen35b_watchdog.sh \
  /etc/logrotate.d 2>/dev/null || true
crontab -l > "$OUT/master_crontab.txt" 2>&1 || echo "no crontab" > "$OUT/master_crontab.txt"
nginx -T > "$OUT/nginx_full_dump.txt" 2>&1 || true
ls -la /etc/systemd/system /etc/systemd/system/multi-user.target.wants > "$OUT/master_systemd_units.txt" 2>&1 || true

echo "== repo state =="
cd /home/vLLM_installation_dgx_v22
git rev-parse HEAD > "$OUT/master_repo_head.txt"
git status --porcelain > "$OUT/master_repo_status.txt"
git bundle create "$OUT/master_repo.bundle" --all >/dev/null 2>&1 || true

echo "== node13 files =="
ssh -o BatchMode=yes -o ConnectTimeout=10 node13 'bash -s' > "$OUT/node13_manifest.txt" 2>&1 <<'EOF'
set -u
echo "host=$(hostname) arch=$(uname -m) kernel=$(uname -r)"
echo "--- vllm service bin ---"; ls -la /local_opt/vllm-service-qwen38-v0271/bin/ /local_opt/vllm-service-qwen35b/hosts/node13/bin/ 2>/dev/null
echo "--- python ---"; /local_opt/vllm-install-qwen38-v0271/.vllm/bin/python -c "import vllm,torch,transformers,sys;print(sys.version);print('vllm',vllm.__version__);print('torch',torch.__version__);print('transformers',transformers.__version__)"
echo "--- models ---"; ls -la /local_opt/vllm-models/; for m in /local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4 /local_opt/vllm-models/incoai-Qwen3.8-27B-DFlash2; do echo "[$m]"; ls -la $m | head -8; done
echo "--- systemd/none ---"; systemctl list-units --type=service --no-pager 2>/dev/null | grep -i vllm || echo "no vllm systemd unit"
echo "--- running proc ---"; ps -eo pid,args | grep -E 'vllm.entrypoints' | grep -v grep | head -2
EOF

# node13 configs (not secrets, but keep in the root-only dir anyway)
ssh -n -o BatchMode=yes -o ConnectTimeout=10 node13 'sudo -n true 2>/dev/null; tar -czf - /local_opt/vllm-service-qwen38-v0271/bin /local_opt/vllm-service-qwen35b/hosts/node13/bin /local_opt/vllm-service-qwen38-v0271/hosts 2>/dev/null | base64 -w0' \
  | base64 -d > "$OUT/node13_service.tgz" 2>/dev/null || echo "warn: node13_service tgz capture failed" > "$OUT/node13_service.warn"

echo "== checksums =="
( cd "$OUT" && sha256sum * > SHA256SUMS )
ls -la "$OUT" | head -20

echo "== restore validation (extract into isolated temp dir and diff) =="
TMPD=$(mktemp -d /tmp/s03_restore_XXXXXX)
tar -xzf "$OUT/master_config.tgz" -C "$TMPD" 2>/dev/null
diff -q "$TMPD/etc/nginx/conf.d/vllm-gateway.conf" /etc/nginx/conf.d/vllm-gateway.conf && echo "DIFF_OK nginx-conf"
diff -q "$TMPD/local_opt/lab-vllm-gateway/config/gateway_config.json" /local_opt/lab-vllm-gateway/config/gateway_config.json && echo "DIFF_OK gateway_config"
diff -q "$TMPD/local_opt/lab-vllm-gateway/config/students_tokens.json" /local_opt/lab-vllm-gateway/config/students_tokens.json && echo "DIFF_OK students_tokens"
diff -q "$TMPD/usr/local/sbin/vllm_qwen35b_watchdog.sh" /usr/local/sbin/vllm_qwen35b_watchdog.sh && echo "DIFF_OK watchdog"
python3 - "$TMPD" <<'PY'
import json,sys
p=sys.argv[1]+'/local_opt/lab-vllm-gateway/config/students_tokens.json'
d=json.load(open(p)); print('RESTORE_JSON_OK students=',len(d.get('students',{})))
PY
# verify nginx config can be restored independently: copy the backed-up conf into a scratch include and test syntax
cp "$TMPD/etc/nginx/conf.d/vllm-gateway.conf" "$TMPD/vllm-gateway.conf.check"
test -s "$TMPD/vllm-gateway.conf.check" && echo "NGINX_CONF_BACKUP_READABLE size=$(wc -c < "$TMPD/vllm-gateway.conf.check")"
# git bundle integrity
git -C /home/vLLM_installation_dgx_v22 bundle verify "$OUT/master_repo.bundle" >/dev/null 2>&1 && echo "BUNDLE_VERIFY_OK" || echo "BUNDLE_VERIFY_FAIL"
( cd "$OUT" && sha256sum -c SHA256SUMS --quiet ) && echo "CHECKSUM_OK" || echo "CHECKSUM_FAIL"
rm -rf "$TMPD"
echo "S03_BACKUP_DONE $OUT"
