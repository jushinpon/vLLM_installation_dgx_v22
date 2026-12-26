# CUTOVER_PLAN.md — S19 controlled production cutover (:9000 → candidate chain)

State before cutover (production):
  students → nginx :9000 (auth map, rpm 60/m, limit_conn 2/4/6) → node13:8000 vLLM (mel_llm)
Validated candidate chain (S09–S15):
  :8008 nginx candidate listener (same auth/limits) → admission gate 127.0.0.1:8009
  → Bifrost 127.0.0.1:8081 → node13:8000

## Preconditions (all must hold)

- S16 soak completed (≥ 24 h, zero unexpected restarts/OOM, success ≥ 99 %).
- S17 regression/security/recovery PASS.
- `nginx -t` OK; contract 11/11 on both :9000 and :8008 right before the change.
- Snapshot (root-only, on master):
  `cp -a /etc/nginx/conf.d/vllm-gateway.conf /root/vllm-gateway.conf.pre_cutover_$(date +%Y%m%dT%H%M%S)`
  and `cat /etc/nginx/conf.d/vllm-gateway.conf` saved under `/local_opt/vllm-backup-v5/cutover_<ts>/`.

## Cutover steps (short, reversible)

1. Add the candidate-chain directives to the **:9000** server's `/v1/` (and `/v1/models`) location, mirroring
   `zz-vllm-gateway-candidate-bifrost.conf`:
   - `proxy_pass http://127.0.0.1:8009;`
   - strip student credentials: `proxy_set_header Authorization "";` + `x-api-key ""; x-goog-api-key ""; api-key "";`
   - inject the internal virtual key: `proxy_set_header x-bf-vk "<BIFROST_INTERNAL_VK from /etc/bifrost/secrets.env>";`
   - `/v1/models`: `sub_filter_types application/json; sub_filter 'vllm/mel_llm' 'mel_llm';`
   Implementation: patch the generator `deploy_nginx_gateway_v022_qwen35b.pl` (so future regenerations keep it)
   OR edit the generated file with `docker`-less sed and reload — prefer the generator patch, then `generate`.
2. `nginx -t && nginx -s reload`.
3. Verify: `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` → 11/11 (includes streaming + alias);
   one real chat request with a student token; check `/v1/models` returns `mel_llm`;
   `curl :8009/_admission/state` and `journalctl -u admission-gate` show traffic.
4. Monitor 15–30 min: gate rejects (429) expected only on overload, zero 5xx; watchdog `COMPONENTS` all 200.

## Rollback (automatic on any contract failure)

```
cp -a /root/vllm-gateway.conf.pre_cutover_<ts> /etc/nginx/conf.d/vllm-gateway.conf
nginx -t && nginx -s reload
GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh   # must be 11/11
```
Rollback touches **server-side nginx only**; students never change anything.
Also documented in ROLLBACK_PLAN.md (S03 backup `/local_opt/vllm-backup-v5/20261225T223922`).

## S20 final verification (after cutover)

- contract 11/11 on :9000 with a real student token; alias mel_llm; streaming works;
- 30-min watchdog window: no PROBE_FAIL, no RESTART_BEGIN;
- gateway metrics: request success rate, gate state sane; no OOM.
