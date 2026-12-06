"""python -m bot.training.counter_stats FILE.jsonl BASE: per-bot table plus paired (same seed) difference vs BASE with 95% CI."""
import json, statistics as st, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
base = sys.argv[2]
by = {}
for r in rows:
    by.setdefault(r["bot"], {})[r["seed"]] = r
print(f"{'bot':44}{'n':>4}{'rank':>7}{'dnq%':>6}{'mean_nw':>10}{'d_rank vs '+base:>20}{'d_nw/1e3':>16}")
for b, d in sorted(by.items(), key=lambda kv: st.fmean(r["rank"] for r in kv[1].values())):
    rs = list(d.values())
    seeds = [s for s in d if s in by.get(base, {})]
    dr = [d[s]["rank"] - by[base][s]["rank"] for s in seeds]
    dn = [(d[s]["nw"] - by[base][s]["nw"]) / 1e3 for s in seeds]
    ci = lambda x: 1.96 * st.stdev(x) / len(x) ** .5 if len(x) > 1 else 0
    print(f"{b:44}{len(rs):4}{st.fmean(r['rank'] for r in rs):7.2f}{100*sum(not r['qualified'] for r in rs)/len(rs):6.1f}"
          f"{st.fmean(r['nw'] for r in rs):10.0f}{st.fmean(dr):+11.2f}+-{ci(dr):.2f}{st.fmean(dn):+10.0f}+-{ci(dn):.0f}")
