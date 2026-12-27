import sys
p = "/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh"
s = open(p).read()
if "--spec-method" in s:
    print("already edited")
else:
    anchor = 'echo "Starting vLLM OpenAI-compatible server..."'
    if anchor not in s:
        raise SystemExit("anchor missing")
    ins = "CMD+=(--spec-method 'qwen4_exp_mtp')\nCMD+=(--spec-tokens '1')\n\n"
    s = s.replace(anchor, ins + anchor, 1)
    open(p, "w").write(s)
    print("edited ok")
