#!/usr/bin/env bash
# node13-side baseline metadata collection (read-only).
set -u
echo "=== HOST ==="
hostname; uname -m; cat /etc/os-release 2>/dev/null | grep PRETTY_NAME
echo "=== VENV ==="
source '/local_opt/vllm-install-qwen38-v0271/.vllm/bin/activate' 2>/dev/null
python3 -c "import vllm,torch,transformers,sys; print('vllm', vllm.__version__); print('torch', torch.__version__); print('cuda', torch.version.cuda); print('transformers', transformers.__version__); print('py', sys.version)"
echo "=== TRITON / FLASHINFER ==="
python3 -c "import triton; print('triton', triton.__version__)" 2>/dev/null
python3 -c "import flashinfer; print('flashinfer', flashinfer.__version__)" 2>/dev/null
echo "=== PACKAGES (relevant) ==="
pip list 2>/dev/null | grep -iE "^(vllm|torch|transformers|triton|flashinfer|numpy|pydantic|openai|huggingface|accelerate|safetensors|compressed-tensors|tokenizers|lm-format-enforcer|huggingface-hub) "
echo "=== GPU ==="
nvidia-smi --query-gpu=driver_version,name,memory.total,compute_cap --format=csv,noheader
echo "=== MODEL DIR ==="
M=/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8
echo "exists: $([ -d "$M" ] && echo yes || echo no)"
echo "file_count: $(ls "$M" | wc -l)"
echo "safetensors_count: $(ls "$M"/*.safetensors 2>/dev/null | wc -l)"
echo "total_size_MiB: $(du -sm "$M" | cut -f1)"
echo "config_json:"; cat "$M/config.json" 2>/dev/null | head -40
echo "=== WEIGHT CHECKSUMS ==="
cd "$M" && find . -maxdepth 1 -type f \( -name '*.safetensors' -o -name '*.json' \) -print0 | sort -z | xargs -0 sha256sum > /tmp/weights_sha256.txt 2>/dev/null
echo "weights_sha256_lines: $(wc -l < /tmp/weights_sha256.txt)"
echo "weights_sha256_first3:"; head -3 /tmp/weights_sha256.txt
echo "index_sha256: $(grep -E 'model.safetensors.index.json' /tmp/weights_sha256.txt | awk '{print $1}')"
echo "=== SYSTEMD ==="
systemctl is-active vllm-mel.service; systemctl is-enabled vllm-mel.service
systemctl show vllm-mel.service -p MainPID -p Restart --value 2>/dev/null
echo "=== VLLM DIR GIT ==="
cd /local_opt/vllm-install-qwen38-v0271/vllm 2>/dev/null && git rev-parse HEAD 2>/dev/null
echo "=== SERVICE ENV RELEVANT ==="
systemctl show vllm-mel.service -p Environment --value 2>/dev/null | head -5