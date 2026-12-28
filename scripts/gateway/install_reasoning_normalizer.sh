#!/usr/bin/env bash
# install_reasoning_normalizer.sh - install the mel_llm reasoning_effort normalizer
# on the master (systemd, 127.0.0.1:8010) and point the nginx gateway at it.
#
# Run on the master from the repo checkout (/home/vLLM_installation_dgx_v22).
#   bash scripts/gateway/install_reasoning_normalizer.sh
#   bash scripts/gateway/install_reasoning_normalizer.sh --revert
#
# What it does (install mode):
#   1. /usr/local/sbin/mel_reasoning_normalizer.py
#   2. systemd unit mel-normalizer.service (Restart=always)
#   3. gateway_config.json: set upstream_host=127.0.0.1 upstream_port=8010
#      (nginx gateway keeps listening :9000; its upstream becomes the normalizer,
#       which forwards to the real backend node13:8000)
#   4. regenerate nginx config + reload (zero-downtime; no vLLM restart)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="$REPO_DIR/scripts/gateway/mel_reasoning_normalizer.py"
DEST="/usr/local/sbin/mel_reasoning_normalizer.py"
UNIT="/etc/systemd/system/mel-normalizer.service"
GATEWAY_CONFIG="/local_opt/lab-vllm-gateway/config/gateway_config.json"
GATEWAY_SCRIPT_NAME="deploy_nginx_gateway_v022_qwen35b.pl"

PORT="8010"
UPSTREAM_HOST="node13"
UPSTREAM_PORT="8000"
REVERT="0"

while [ $# -gt 0 ]; do
  case "$1" in
    --revert) REVERT="1"; shift ;;
    --port) PORT="$2"; shift 2 ;;
    --upstream) UPSTREAM_HOST="$2"; shift 2 ;;
    --upstream-port) UPSTREAM_PORT="$2"; shift 2 ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

update_gateway_config() { # $1 = set|clear
  python3 - "$GATEWAY_CONFIG" "$1" "$PORT" <<'PY'
import json, sys
path, mode, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
try:
    with open(path) as fh:
        cfg = json.load(fh)
except Exception:
    cfg = {}
if mode == "set":
    cfg["upstream_host"] = "127.0.0.1"
    cfg["upstream_port"] = port
else:
    cfg.pop("upstream_host", None)
    cfg.pop("upstream_port", None)
with open(path, "w") as fh:
    json.dump(cfg, fh, indent=3, sort_keys=True)
    fh.write("\n")
print("gateway_config upstream: %s" % (mode,))
PY
}

reload_gateway() {
  cd "$REPO_DIR"
  nginx -t >/dev/null
  perl "$GATEWAY_SCRIPT_NAME" reload
}

if [ "$REVERT" = "1" ]; then
  echo "=== reverting: gateway upstream back to backend ==="
  update_gateway_config clear
  systemctl disable --now mel-normalizer.service 2>/dev/null || true
  rm -f "$UNIT"
  systemctl daemon-reload
  reload_gateway
  grep -n "proxy_pass http" /etc/nginx/conf.d/vllm-gateway.conf | head -4
  echo "REVERT OK (upstream keys removed; normalizer service stopped/disabled)"
  exit 0
fi

echo "=== installing normalizer service ==="
install -m 0755 "$SRC" "$DEST"

cat > "$UNIT" <<EOF
[Unit]
Description=mel_llm reasoning_effort normalizer (127.0.0.1:$PORT -> $UPSTREAM_HOST:$UPSTREAM_PORT)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 $DEST --listen 127.0.0.1 --port $PORT --upstream $UPSTREAM_HOST --upstream-port $UPSTREAM_PORT
Restart=always
RestartSec=2
StandardError=journal
StandardOutput=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable mel-normalizer.service
systemctl restart mel-normalizer.service

echo "=== waiting for normalizer /health ==="
ok=0
for i in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://127.0.0.1:$PORT/health" || true)
  if [ "$code" = "200" ]; then ok=1; break; fi
  sleep 0.5
done
if [ "$ok" != "1" ]; then
  echo "normalizer did not become healthy (upstream $UPSTREAM_HOST:$UPSTREAM_PORT?)" >&2
  journalctl -u mel-normalizer.service -n 30 --no-pager >&2 || true
  exit 1
fi

echo "=== switching gateway upstream to 127.0.0.1:$PORT ==="
update_gateway_config set
reload_gateway

echo "=== verify ==="
grep -n "proxy_pass http" /etc/nginx/conf.d/vllm-gateway.conf | head -4
curl -s -o /dev/null -w 'gateway_healthz=%{http_code}\n' -m 5 http://127.0.0.1:9000/healthz
systemctl is-active mel-normalizer.service
echo "INSTALL OK"
