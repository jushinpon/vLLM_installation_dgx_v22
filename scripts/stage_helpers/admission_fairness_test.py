#!/usr/bin/env python3
"""S11 fairness + token-budget probes."""
import concurrent.futures, http.client, json, sys, time


def secrets():
    d = {}
    for line in open("/root/.bifrost_secrets"):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            d[k] = v
    return d


VK = secrets().get("BIFROST_INTERNAL_VK", "")


def post(student, max_tokens=8, content="Reply exactly with: OK"):
    body = json.dumps({"model": "mel_llm", "messages": [{"role": "user", "content": content}],
                       "max_tokens": max_tokens, "temperature": 0,
                       "reasoning_effort": "none"}).encode()
    c = http.client.HTTPConnection("127.0.0.1", 8009, timeout=120)
    c.request("POST", "/v1/chat/completions", body=body, headers={
        "Content-Type": "application/json", "x-bf-vk": VK, "X-Student-ID": student})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status


def fairness():
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as ex:
        flood = [ex.submit(post, "flood", 300) for _ in range(20)]
        time.sleep(0.2)
        t0 = time.time()
        other = ex.submit(post, "other", 8)
        st_other = other.result()
        waited = time.time() - t0
        res = [f.result() for f in flood]
    codes = {}
    for s in res:
        codes[s] = codes.get(s, 0) + 1
    print("fairness flood", codes, "other_status", st_other, "other_wait_s", round(waited, 1))


def tokencap():
    # only meaningful when gate runs with a small --token-budget
    st = post("tokbig", 60000)
    print("tokencap_status", st)


if __name__ == "__main__":
    if sys.argv[1] == "fairness":
        fairness()
    else:
        tokencap()
