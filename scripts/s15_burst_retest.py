#!/usr/bin/env python3
"""S15 follow-up: burst retest after enabling Bifrost provider retries (python3.6, master)."""
import concurrent.futures, http.client, json, time

CAND = ("127.0.0.1", 8008)


def toks():
    d = json.load(open("/local_opt/lab-vllm-gateway/config/students_tokens.json"))
    return {k: v["token"] for k, v in d["students"].items() if k.startswith("s15b") and v.get("enabled")}


def req(tok, prompt):
    body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 48, "temperature": 0, "reasoning_effort": "none"}, ensure_ascii=False).encode()
    t0 = time.time()
    c = http.client.HTTPConnection(CAND[0], CAND[1], timeout=300)
    try:
        c.request("POST", "/v1/chat/completions", body=body, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + tok})
        r = c.getresponse()
        data = r.read()[:200].decode("utf-8", "replace")
        c.close()
        return {"status": r.status, "t": time.time() - t0, "err": data[:120] if r.status != 200 else ""}
    except Exception as e:
        return {"status": 0, "t": time.time() - t0, "err": type(e).__name__ + str(e)[:100]}


def burst(label, per_student):
    tk = toks()
    jobs = [(sid, tk[sid], "Say one short sentence about topic %d." % j) for sid in sorted(tk) for j in range(per_student)]
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        res = [f.result() for f in [ex.submit(req, t, p) for _, t, p in jobs]]
    codes = {}
    for r in res:
        codes[str(r["status"])] = codes.get(str(r["status"]), 0) + 1
    errs = [r["err"] for r in res if r["status"] != 200][:2]
    print(label, "n=", len(jobs), "codes=", codes, "elapsed=%.1fs" % (time.time() - t0), "errs=", errs)
    return codes


tk = toks()
print("students", len(tk))
burst("burst20", 2)
time.sleep(9)
burst("burst40", 4)
time.sleep(9)
res = [req(tk[sid], "Reply OK") for sid in sorted(tk)]
codes = {}
for r in res:
    codes[str(r["status"])] = codes.get(str(r["status"]), 0) + 1
print("sequential10", codes)
