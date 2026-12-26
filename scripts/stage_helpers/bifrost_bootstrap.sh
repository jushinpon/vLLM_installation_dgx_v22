#!/usr/bin/env bash
# S09: bootstrap Bifrost auth (setup token from config.json env, first admin), create internal virtual key.
# Secrets are generated on the host and stored root-only; nothing is printed.
set -euo pipefail
APP=/local_opt/bifrost
SEC=/root/.bifrost_secrets
if [[ ! -f $SEC ]]; then
  umask 077
  SETUP_TOK=$(openssl rand -hex 24)
  ADMIN_PW="$(openssl rand -base64 24 | tr -d '/+=' | tr -d '\n' | cut -c1-20)!"
  cat > $SEC <<EOF
BIFROST_SETUP_TOKEN=$SETUP_TOK
BIFROST_ADMIN_USER=bfadmin
BIFROST_ADMIN_PASSWORD=$ADMIN_PW
EOF
  chmod 600 $SEC
fi
set -a; source $SEC; set +a
# config.json: reference env for setup_token (not stored literally)
python3 - <<'PY'
import json
p='/local_opt/bifrost/config.json'
c=json.load(open(p))
c['setup_token']='env.BIFROST_SETUP_TOKEN'
json.dump(c,open(p,'w'),indent=2)
print('config.json updated with env setup_token')
PY
pkill -x bifrost-http || true
sleep 2
cd $APP
BIFROST_SETUP_TOKEN="$BIFROST_SETUP_TOKEN" nohup setsid ./bifrost-http \
  -app-dir $APP -host 127.0.0.1 -port 8081 -log-style pretty \
  > $APP/bifrost.log 2>&1 < /dev/null &
sleep 7
echo "== is-auth-enabled"
curl -s -m 10 http://127.0.0.1:8081/api/session/is-auth-enabled; echo
echo "== get config with setup token"
curl -s -m 15 -H "X-Bifrost-Setup-Token: $BIFROST_SETUP_TOKEN" http://127.0.0.1:8081/api/config -o /tmp/bcfg_cur.json -w "http=%{http_code}\n"
head -c 300 /tmp/bcfg_cur.json; echo
python3 - <<'PY'
import json, os
cur=json.load(open('/tmp/bcfg_cur.json'))
tok=os.environ['BIFROST_SETUP_TOKEN']; pw=os.environ['BIFROST_ADMIN_PASSWORD']
body={
  "client_config": cur.get("client_config", {}),
  "framework_config": cur.get("framework_config", {}),
  "auth_config": {
     "is_enabled": True,
     "admin_username": {"value": os.environ.get("BIFROST_ADMIN_USER","bfadmin")},
     "admin_password": {"value": pw},
     "setup_token": tok,
  },
}
open('/tmp/bcfg_put.json','w').write(json.dumps(body))
print('payload keys', list(body.keys()))
PY
echo "== put config (create first admin)"
curl -s -m 20 -X PUT -H "Content-Type: application/json" -H "X-Bifrost-Setup-Token: $BIFROST_SETUP_TOKEN" --data @/tmp/bcfg_put.json http://127.0.0.1:8081/api/config -o /tmp/bcfg_put_resp.txt -w "http=%{http_code}\n"
head -c 300 /tmp/bcfg_put_resp.txt; echo
echo "== unauth admin check"
curl -s -m 10 -o /dev/null -w "unauth_vk_list=%{http_code}\n" http://127.0.0.1:8081/api/governance/virtual-keys
echo "== authed vk create"
curl -s -m 20 -u "$BIFROST_ADMIN_USER:$BIFROST_ADMIN_PASSWORD" -H "Content-Type: application/json" -X POST \
  -d '{"name":"lab-internal","description":"nginx -> bifrost internal hop","provider_configs":[{"provider":"vllm","allowed_models":["mel_llm"]}]}' \
  http://127.0.0.1:8081/api/governance/virtual-keys -o /tmp/vk_resp.json -w "http=%{http_code}\n"
python3 - <<'PY'
import json
d=json.load(open('/tmp/vk_resp.json'))
print('resp_keys', sorted(d.keys())[:12])
vk = d.get('virtual_key') or d.get('virtual_keys') or d
key = None
if isinstance(vk, dict):
    print('vk fields', sorted(vk.keys())[:20])
    key = vk.get('value') or vk.get('key') or vk.get('virtual_key')
print('got_key', bool(key), 'prefix', (key or '')[:6])
if key:
    open('/root/.bifrost_secrets','a').write('BIFROST_INTERNAL_VK=%s\n'%key)
    import os; os.chmod('/root/.bifrost_secrets',0o600)
    print('stored internal vk root-only')
PY
