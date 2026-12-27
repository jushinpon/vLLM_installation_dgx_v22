#!/usr/bin/env python3
"""bench_matrix.py - reproducible vLLM/SGLang OpenAI-compat benchmark harness.

Measures TTFT, total latency, output tokens/s, prompt tokens/s for a fixed prompt set.
Usage:
  python3 bench_matrix.py --base-url http://127.0.0.1:8000/v1 --api-key $KEY \
    --model mel_llm --label A0 --out reports/stage_05/raw_logs/A0.jsonl --runs 3

No secrets are written to output (api key never stored). Streaming used for TTFT.
"""
import argparse, json, time, statistics, urllib.request, os, sys

PROMPTS = [
    {"id":"short_qa","messages":[{"role":"user","content":"Explain FP8 quantization in one paragraph."}],"max_tokens":128},
    {"id":"math","messages":[{"role":"user","content":"Solve step by step: A 2kg block slides down a 30 degree frictionless incline for 3m. Find its speed at the bottom."}],"max_tokens":256},
    {"id":"code","messages":[{"role":"user","content":"Write a Python function that computes SHA256 of a file path and returns hex digest. Handle errors."}],"max_tokens":256},
    {"id":"science","messages":[{"role":"user","content":"Compare DFT PBE and HSE06 for band gap prediction of GaN. Be precise and concise."}],"max_tokens":256},
]

def stream_once(base, key, model, item, timeout=300):
    url = base.rstrip('/') + '/chat/completions'
    body = json.dumps({"model":model,"messages":item["messages"],"max_tokens":item["max_tokens"],
                       "temperature":0,"stream":True,"stream_options":{"include_usage":True}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    t0=time.time(); first=None; chunks=0; usage=None; err=None; status=None
    try:
        r=urllib.request.urlopen(req, timeout=timeout); status=r.status
        for raw in r:
            line=raw.decode('utf-8','replace').strip()
            if not line.startswith('data:'): continue
            payload=line[5:].strip()
            if payload=='[DONE]': break
            try: d=json.loads(payload)
            except: continue
            if d.get('usage'): usage=d['usage']
            ch=(d.get('choices') or [{}])[0]
            delta=ch.get('delta') or {}
            if delta.get('content') or delta.get('reasoning_content') or delta.get('tool_calls'):
                now=time.time()
                if first is None: first=now
                chunks+=1
    except Exception as e:
        err=str(e)[:300]
    t1=time.time()
    comp=(usage or {}).get('completion_tokens')
    prompt_tok=(usage or {}).get('prompt_tokens')
    total=t1-t0
    ttft=(first-t0) if first else None
    gen=(t1-first) if first else None
    tps=(comp/gen) if (comp and gen and gen>0) else None
    return {"ok":err is None and status==200,"status":status,"err":err,"ttft_s":ttft,"total_s":total,
            "completion_tokens":comp,"prompt_tokens":prompt_tok,"output_tok_s":tps,"chunks":chunks}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--base-url', required=True)
    ap.add_argument('--api-key', default=os.environ.get('OPENAI_API_KEY',''))
    ap.add_argument('--model', default='mel_llm')
    ap.add_argument('--label', default='candidate')
    ap.add_argument('--out', required=True)
    ap.add_argument('--runs', type=int, default=3)
    ap.add_argument('--concurrency', type=int, default=1, help='recorded only; harness runs sequentially (use external driver for concurrency)')
    args=ap.parse_args()
    if not args.api_key:
        print('ERROR: --api-key or OPENAI_API_KEY required', file=sys.stderr); sys.exit(2)
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    rows=[]
    for run in range(1,args.runs+1):
        for item in PROMPTS:
            rec={"label":args.label,"run":run,"prompt_id":item["id"],"model":args.model,"concurrency":args.concurrency,"ts":time.strftime('%Y-%m-%dT%H:%M:%S%z')}
            rec.update(stream_once(args.base_url, args.api_key, args.model, item))
            rows.append(rec)
            with open(args.out,'a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
            print(json.dumps({k:rec[k] for k in ('label','run','prompt_id','ok','ttft_s','total_s','completion_tokens','output_tok_s')}))
    # summary
    ok=[r for r in rows if r['ok'] and r.get('output_tok_s')]
    summary={"label":args.label,"runs":args.runs,"n":len(rows),"ok":len(ok),
             "median_tok_s":statistics.median([r['output_tok_s'] for r in ok]) if ok else None,
             "median_ttft_s":statistics.median([r['ttft_s'] for r in ok if r.get('ttft_s')]) if ok else None,
             "median_total_s":statistics.median([r['total_s'] for r in ok]) if ok else None}
    print('SUMMARY',json.dumps(summary))
    sum_path=args.out.replace('.jsonl','_summary.json')
    with open(sum_path,'w',encoding='utf-8') as f: json.dump({"summary":summary,"rows":rows},f,indent=2,ensure_ascii=False)
    print('WROTE',sum_path)

if __name__=='__main__':
    main()
