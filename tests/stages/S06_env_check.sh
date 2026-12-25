#!/usr/bin/env bash
# S06 acceptance: candidate vLLM environment is usable on the GPU (run on node13).
#   bash tests/stages/S06_env_check.sh [/local_opt/vllm-install-qwen38-v0271]
# NOTE: requires GPU memory headroom. With the production vLLM running at
# gpu-memory-utilization 0.85 on a 121 GiB unified-memory GB10, even a 1024x1024
# matmul fails with CUDA out of memory (observed 2026-12-25 22:55). Run only in
# an authorized maintenance window (vLLM stopped).
set -u
INST="${1:-/local_opt/vllm-install-qwen38-v0271}"
PY="$INST/.vllm/bin/python"
[ -x "$PY" ] || { echo "FAIL: python not found at $PY"; exit 1; }
"$PY" - "$INST" <<'PY'
import importlib.util, sys
import torch
ok = True
def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (" " + detail if detail else ""))
    if not cond: ok = False

check("torch_import", True, torch.__version__)
check("cuda_available", torch.cuda.is_available(), str(torch.version.cuda))
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    check("gpu_detected", "GB10" in p.name, f"{p.name} cc={p.major}.{p.minor} memGiB={int(p.total_memory/2**30)}")
    try:
        a = torch.randn((512, 512), device="cuda")
        b = (a @ a).sum().item()
        check("gpu_matmul", True, f"sum={b:.3f}")
    except Exception as e:
        check("gpu_matmul", False, f"{type(e).__name__}: {e}")
    try:
        x = torch.randn((64, 64), device="cuda", dtype=torch.bfloat16)
        (x @ x).sum().item()
        check("gpu_bf16", True)
    except Exception as e:
        check("gpu_bf16", False, f"{type(e).__name__}: {e}")
import vllm
check("vllm_import", True, vllm.__version__)
for m in ("vllm.v1.engine.core", "vllm.entrypoints.openai.api_server"):
    check("module_" + m.split(".")[-1], importlib.util.find_spec(m) is not None)
import glob, os
sos = glob.glob(os.path.join(os.path.dirname(vllm.__file__), "*.abi3.so"))
check("compiled_ext_loaded", len(sos) > 0, f"{len(sos)} abi3 .so files")
sys.exit(0 if ok else 1)
PY
