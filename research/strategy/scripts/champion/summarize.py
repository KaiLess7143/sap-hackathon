"""Compact markdown tables from run_ablation JSON files.

  python -m champion.summarize champion/results/ablation20.json [--size 20]
Cell format: ΔNW (k) ± CI · Δrank · DNQ% of the variant (paired vs 'champ').
"""
from __future__ import annotations

import json
import sys

from .run_ablation import paired, summarize


def main(argv=None):
    argv = argv or sys.argv[1:]
    path = argv[0]
    d = json.load(open(path))
    raw = d["raw"]
    cells = list(raw)
    variants = list(next(iter(raw.values())))
    out = ["| variantă | " + " | ".join(cells) + " | medie ΔNW | medie Δrank | DNQ max |",
           "|---" * (len(cells) + 4) + "|"]
    for v in variants:
        row, dn_all, dr_all, dnq_max = [], [], [], 0
        for c in cells:
            rows = raw[c][v]
            s = summarize(rows)
            dnq_max = max(dnq_max, s["dnq"])
            if v == "champ":
                row.append(f"{s['nw'] / 1000:,.0f}k · r{s['rank']:.2f} · {s['dnq']:.0f}%")
                continue
            dn, dci, dr, rci = paired(rows, raw[c]["champ"])
            dn_all.append(dn)
            dr_all.append(dr)
            sig = "**" if abs(dn) > dci else ""
            row.append(f"{sig}{dn / 1000:+.1f}k{sig} ±{dci / 1000:.1f} · {dr:+.2f} · {s['dnq']:.0f}%")
        mean_dn = f"{sum(dn_all) / len(dn_all) / 1000:+.1f}k" if dn_all else "—"
        mean_dr = f"{sum(dr_all) / len(dr_all):+.2f}" if dr_all else "—"
        out.append(f"| {v} | " + " | ".join(row) + f" | {mean_dn} | {mean_dr} | {dnq_max:.0f}% |")
    print("\n".join(out))


if __name__ == "__main__":
    main()
