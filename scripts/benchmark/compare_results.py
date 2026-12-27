#!/usr/bin/env python3
"""compare_results.py - build the candidate comparison markdown from bench/soak/probe JSON files.

Usage: python3 compare_results.py <dir_with_A0,A2,A3,A4 files> > comparison.md
Files expected (optional): <label>_bench_summary.json, <label>_soak_summary.json, <label>_probes.json
"""
import glob, json, os, sys


def load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "."
    labels = []
    for p in sorted(glob.glob(os.path.join(d, "*_bench_summary.json"))):
        labels.append(os.path.basename(p).replace("_bench_summary.json", ""))
    rows = []
    for lab in labels:
        b = load(os.path.join(d, lab + "_bench_summary.json")) or {}
        s = load(os.path.join(d, lab + "_soak_summary.json")) or {}
        pr = load(os.path.join(d, lab + "_probes.json")) or {}
        summ = {x.get("phase"): x for x in b.get("summaries", []) if x.get("phase")}
        c1 = summ.get("single_c1", {})
        c4 = summ.get("conc_4", {})
        c10 = summ.get("conc_10", {})
        lc = summ.get("long_context", {})
        rows.append({
            "label": lab,
            "c1_tok_s": c1.get("single_tok_s_median"),
            "c1_agg": c1.get("agg_tok_s"),
            "c1_ttft": c1.get("ttft_p50"),
            "c4_agg": c4.get("agg_tok_s"),
            "c4_ttft95": c4.get("ttft_p95"),
            "c10_agg": c10.get("agg_tok_s"),
            "c10_per_client": c10.get("per_client_tok_s"),
            "c10_ttft95": c10.get("ttft_p95"),
            "long_prompt_tok_s": lc.get("prompt_tok_s"),
            "long_ttft": lc.get("ttft"),
            "bench_failed": sum(x.get("failed", 0) for x in summ.values()),
            "probes_pass": pr.get("PROBES", "n/a") if isinstance(pr, dict) else "n/a",
            "soak_samples": s.get("samples"),
            "soak_health_bad": s.get("health_bad"),
            "soak_chat_bad": s.get("chat_bad"),
            "soak_kv_max": s.get("kv_max"),
        })
    def f(x, n=2):
        return ("%%.%df" % n) % x if isinstance(x, (int, float)) else "-"
    print("| Candidate | c1 tok/s (median) | c1 TTFT p50 s | c4 agg tok/s | c4 TTFT p95 | c10 agg tok/s | c10 per-client | c10 TTFT p95 | 110K prompt tok/s | probes | soak samples | soak bad (health/chat) |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for r in rows:
        print("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s/%s |" % (
            r["label"], f(r["c1_tok_s"]), f(r["c1_ttft"], 3), f(r["c4_agg"]), f(r["c4_ttft95"], 3),
            f(r["c10_agg"]), f(r["c10_per_client"]), f(r["c10_ttft95"], 3), f(r["long_prompt_tok_s"], 0),
            r["probes_pass"], r["soak_samples"] if r["soak_samples"] is not None else "-",
            r["soak_health_bad"] if r["soak_health_bad"] is not None else "-",
            r["soak_chat_bad"] if r["soak_chat_bad"] is not None else "-"))


if __name__ == "__main__":
    main()
