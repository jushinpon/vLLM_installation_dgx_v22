#!/usr/bin/env bash
# Apply A2 to production: add MTP spec-method qwen4_exp_mtp + spec-tokens 1 to the vllm-mel launch script on node13.
set -euo pipefail
TS=$(date +%Y%m%dT%H%M%S)
BSH=/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh
BK=/local_opt/vllm-backup-v5/pre_a2_${TS}

ssh -o BatchMode=yes node13 "set -e; mkdir -p $BK; cp -p $BSH $BK/launch_vllm_v022_qwen35b_node13.sh.bak_A0; (cd $BK && sha256sum launch_vllm_v022_qwen35b_node13.sh.bak_A0 > SHA256SUMS; cat SHA256SUMS)"

if ssh -o BatchMode=yes node13 "grep -q \"spec-method\" $BSH" 2>/dev/null; then
  echo "spec-method already present -- not editing"
else
  ssh -o BatchMode=yes node13 python3 - <<PY
p = "$BSH"
s = open(p).read()
anchor = 'echo "Starting vLLM OpenAI-compatible server..."'
if anchor not in s:
    raise SystemExit("anchor missing")
ins = "CMD+=(--spec-method 'qwen4_exp_mtp')\\nCMD+=(--spec-tokens '1')\\n\\n"
s = s.replace(anchor, ins + anchor, 1)
open(p, "w").write(s)
print("edited")
PY
fi
ssh -o BatchMode=yes node13 "bash -n $BSH && echo syntax_ok; grep -n 'spec-method\|spec-tokens\|max-model-len' $BSH"
