#!/usr/bin/env bash
# S0-AT09/AT10 baseline metadata collection (read-only). Prints compact key=value lines.
set -u
echo "=== GIT ==="
cd /home/vLLM_installation_dgx_v22 && git rev-parse HEAD && git log -1 --format='%H|%cI|%s'
echo "=== MODEL FILES ==="
M=/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8
ls "$M" | head -5
echo "file_count: $(ls "$M" | wc -l)"
echo "safetensors_count: $(ls "$M"/*.safetensors 2>/dev/null | wc -l)"
echo "total_size_MiB: $(du -sm "$M" | cut -f1)"
echo "=== WEIGHT CHECKSUM (sha256 of safetensors + index) ==="
cd "$M" && find . -maxdepth 1 -type f \( -name '*.safetensors' -o -name '*.json' \) -print0 | sort -z | xargs -0 sha256sum > /tmp/weights_sha256.txt 2>/dev/null
echo "weights_sha256_lines: $(wc -l < /tmp/weights_sha256.txt)"
echo "weights_sha256_first3:"; head -3 /tmp/weights_sha256.txt
echo "=== PACKAGES (node13 vllm env) ==="
python3 -m pip list 2>/dev/null | grep -iE "^(vllm|torch|transformers|triton|flashinfer|numpy|pydantic|openai|huggingface|accelerate|safetensors|torchao|compressed-tensors|lm-format-enforcer|tokenizers) " 
echo "=== VLLM VERSION ==="
python3 -c "import vllm; print(vllm.__version__)" 2>/dev/null
echo "=== CUDA / DRIVER ==="
nvidia-smi --query-gpu=driver_version,name,memory.total --format=csv,noheader 2>/dev/null
echo "=== LAUNCH ARGS (from service unit) ==="
systemctl cat vllm-mel.service 2>/dev/null | grep -E "ExecStart|Environment" | head -20
echo "=== gateway config hash (no contents) ==="
sha256sum /local_opt/lab-vllm-gateway/config/gateway_config.json /local_opt/lab-vllm-gateway/config/students_tokens.json /etc/nginx/conf.d/vllm-gateway.conf 2>/dev/null
echo "=== students count ==="
python3 -c "import json;print(len(json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'))['students']))"
echo "=== MAIN PID ==="
systemctl show vllm-mel.service -p MainPID --value 2>/dev/null
echo "=== ENV VLLM VERSION FILE ==="
cat /local_opt/vllm-install-qwen38-v0271/version 2>/dev/null || true