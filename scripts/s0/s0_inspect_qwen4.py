import json, os
paths = {
    "qwen4": "/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8/config.json",
    "qwen3_6_35b": "/local_opt/vllm-models/Qwen-Qwen3.6-35B-A3B-FP8/config.json",
}
for name, p in paths.items():
    print("=== ", name, p, "exists:", os.path.exists(p))
    if not os.path.exists(p):
        continue
    d = json.load(open(p))
    print("model_type:", d.get("model_type"))
    print("architectures:", d.get("architectures"))
    print("name_or_path:", d.get("name_or_path"))
    print("dtype:", d.get("dtype"), "torch_dtype:", d.get("torch_dtype"))
    tc = d.get("text_config", {})
    print("text model_type:", tc.get("model_type"))
    print("text hidden_size:", tc.get("hidden_size"), "num_experts:", tc.get("num_experts"),
          "num_layers:", tc.get("num_layers"), "num_experts_per_tok:", tc.get("num_experts_per_tok"))
    # look for mtp / draft related keys
    for k in d:
        if "mtp" in k.lower() or "draft" in k.lower() or "spec" in k.lower():
            print("TOP KEY", k, "=", str(d[k])[:200])
    print()
# tokenizer / model file listing for qwen4
import subprocess
print("qwen4 top-level files:")
print(subprocess.run(["ls", "/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8"], capture_output=True, text=True).stdout[:1500])