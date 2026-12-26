#!/usr/bin/env python3
"""S16 soak test (python3.6, master, runs as systemd vllm-soak.service).

Every 5 minutes samples:
  public gateway health + a tiny chat (student s16soak) through :9000
  every 3rd cycle: the same tiny chat through the candidate path :8008
  component health: bifrost :8081/health, admission gate :8009/_admission/state, nginx :9000/healthz
  node13: Mem available, vllm kv_cache_usage_perc, num_requests_running, MainPID, nvidia mem used
  watchdog state: fail_count, last_restart_epoch
  OOM counters: dmesg oom-kill lines, vllm log OOM lines
Writes /root/soak_samples.jsonl (one per cycle) and /root/soak_status.json.
Stops after SOAK_HOURS (default 24.1) hours or when /root/soak.stop exists.
"""
import http.client
import json
import os
import subprocess
import time
import urllib.request

INTERVAL = 300.0
SOAK_HOURS = float(os.environ.get("SOAK_HOURS", "24.1"))
STUDENT = "s16soak"
SAMPLES = "/root/soak_samples.jsonl"
STATUS = "/root/soak_status.json"
STOP = "/root/soak.stop"


def student_token():
    d = json.load(open("/local_opt/lab-vllm-gateway/config/students_tokens.json"))
    for k, v in sorted(d["students"].items()):
        if k == STUDENT and isinstance(v, dict) and v.get("enabled"):
            return v["token"]
    raise SystemExit("soak student %s missing" % STUDENT)


def http_code(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status
    except Exception as e:
        return 0


def chat(port, tok, timeout=120):
    body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": "Reply with OK"}],
                       "max_tokens": 16, "temperature": 0, "reasoning_effort": "none"}).encode()
    t0 = time.time()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("POST", "/v1/chat/completions", body=body, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + tok})
        r = c.getresponse()
        data = r.read()[:150].decode("utf-8", "replace")
        c.close()
        return {"ok": r.status == 200, "status": r.status, "t": round(time.time() - t0, 2),
                "err": "" if r.status == 200 else data[:120]}
    except Exception as e:
        return {"ok": False, "status": 0, "t": round(time.time() - t0, 2),
                "err": type(e).__name__ + ":" + str(e)[:100]}


def node13_snapshot():
    cmd = ("free -m | sed -n 2p; "
           "systemctl show -p MainPID --value vllm-mel.service; "
           "curl -s -m 3 http://127.0.0.1:8000/metrics | grep -E '^(vllm:kv_cache_usage_perc|vllm:num_requests_running)' ; "
           "nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits; "
           "dmesg -T 2>/dev/null | grep -icE 'oom-kill|Killed process' || true; "
           "tr '\\r' '\\n' < /local_opt/vllm-service-qwen35b/hosts/node13/logs/vllm_server.log | grep -acE 'out of memory|OutOfMemory' || true")
    out = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "node13", cmd],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode("utf-8", "replace")
    snap = {"mem_available_MiB": None, "main_pid": None, "kv_cache_usage_perc": None,
            "num_requests_running": None, "gpu_mem_used_MiB": None, "dmesg_oom_kills": None, "vllm_oom_lines": None}
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    for l in lines:
        if l.startswith("Mem:"):
            toks = l.split()
            try:
                snap["mem_available_MiB"] = int(toks[-1])
            except Exception:
                pass
        elif l.isdigit() and snap["main_pid"] is None:
            snap["main_pid"] = int(l)
        elif l.startswith("vllm:kv_cache_usage_perc"):
            snap["kv_cache_usage_perc"] = float(l.split()[-1])
        elif l.startswith("vllm:num_requests_running"):
            snap["num_requests_running"] = float(l.split()[-1])
    # trailing numeric lines: gpu mem, dmesg count, vllm log count
    nums = []
    for l in lines:
        try:
            nums.append(int(l))
        except Exception:
            pass
    if len(nums) >= 3:
        snap["dmesg_oom_kills"] = nums[-2]
        snap["vllm_oom_lines"] = nums[-1]
    return snap


def wd_state():
    st = {"wd_fail_count": None, "wd_last_restart": None}
    try:
        v = open("/var/lib/vllm_qwen35b_watchdog/fail_count").read().strip()
        st["wd_fail_count"] = int(v) if v.isdigit() else None
    except Exception:
        pass
    try:
        v = open("/var/lib/vllm_qwen35b_watchdog/last_restart_epoch").read().strip()
        st["wd_last_restart"] = int(v) if v.isdigit() else None
    except Exception:
        pass
    return st


def main():
    tok = student_token()
    t_start = time.time()
    deadline = t_start + SOAK_HOURS * 3600.0
    cycles = 0
    fails_pub = 0
    fails_cand = 0
    restarts = 0
    first_restart = None
    while time.time() < deadline and not os.path.exists(STOP):
        cyc0 = time.time()
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "epoch": int(cyc0), "cycle": cycles}
        rec["health_public"] = http_code("http://127.0.0.1:9000/healthz")
        rec["health_candidate"] = http_code("http://127.0.0.1:8008/healthz")
        rec["bifrost_health"] = http_code("http://127.0.0.1:8081/health")
        rec["gate_state"] = http_code("http://127.0.0.1:8009/_admission/state")
        rec["chat_public"] = chat(9000, tok)
        if cycles % 3 == 0:
            rec["chat_candidate"] = chat(8008, tok)
        rec.update(node13_snapshot())
        rec.update(wd_state())
        try:
            rec["kernel_oom_dmesg_master"] = int(subprocess.run(
                ["bash", "-lc", "dmesg -T 2>/dev/null | grep -icE 'oom-kill|Killed process' || true"],
                stdout=subprocess.PIPE).stdout.decode().strip() or 0)
        except Exception:
            pass
        if not rec["chat_public"].get("ok"):
            fails_pub += 1
        if rec.get("chat_candidate") and not rec["chat_candidate"].get("ok"):
            fails_cand += 1
        if rec.get("wd_last_restart") and first_restart is None:
            first_restart = rec["wd_last_restart"]
        cycles += 1
        with open(SAMPLES, "a") as f:
            f.write(json.dumps(rec) + "\n")
        elapsed = time.time() - t_start
        status = {
            "start_epoch": int(t_start), "start_iso": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t_start)),
            "target_hours": SOAK_HOURS, "elapsed_s": int(elapsed), "elapsed_h": round(elapsed / 3600.0, 2),
            "cycles": cycles, "fail_public": fails_pub, "fail_candidate": fails_cand,
            "wd_last_restart_seen": first_restart,
            "complete_24h": elapsed >= 24 * 3600,
            "last": rec,
        }
        with open(STATUS + ".tmp", "w") as f:
            json.dump(status, f, indent=1)
        os.rename(STATUS + ".tmp", STATUS)
        # sleep until next cycle
        sleep_for = max(5.0, INTERVAL - (time.time() - cyc0))
        t_end = time.time() + sleep_for
        while time.time() < t_end and not os.path.exists(STOP):
            time.sleep(min(5.0, t_end - time.time()))
    # final
    elapsed = time.time() - t_start
    status = json.load(open(STATUS))
    status.update({
        "finished": True, "end_epoch": int(time.time()), "elapsed_s": int(elapsed),
        "elapsed_h": round(elapsed / 3600.0, 2), "cycles": cycles,
        "fail_public": fails_pub, "fail_candidate": fails_cand, "complete_24h": elapsed >= 24 * 3600,
    })
    json.dump(status, open(STATUS, "w"), indent=1)


if __name__ == "__main__":
    main()
