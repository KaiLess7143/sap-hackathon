"""Summarize observable Apex/Q-Jumper latency telemetry; no live calls."""
from __future__ import annotations

import argparse
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path


def quantiles(xs):
    xs = sorted(float(x) for x in xs)
    if not xs: return {"n": 0}
    def q(p):
        return xs[min(len(xs)-1, max(0, math.ceil(len(xs)*p)-1))]
    return {"n": len(xs), "min": xs[0], "p50": q(.5), "p95": q(.95), "p99": q(.99), "max": xs[-1], "mean": statistics.mean(xs)}


def summarize(run):
    http = []
    for line in (run / "http.jsonl").read_text(errors="replace").splitlines():
        try: x = json.loads(line)
        except json.JSONDecodeError: continue
        if isinstance(x, dict) and x.get("ms") is not None: http.append(x)
    decisions = []
    for line in (run / "decisions.jsonl").read_text(errors="replace").splitlines():
        try: x = json.loads(line)
        except json.JSONDecodeError: continue
        if isinstance(x, dict): decisions.append(x)
    posts = [x for x in http if x.get("method") == "POST" and "/auction/bid" in x.get("path", "")]
    auction = [x for x in decisions if x.get("kind") == "auction"]
    margins = [x["deadline_margin_ms"] for x in auction if isinstance(x.get("deadline_margin_ms"), (int,float))]
    sent = [s for x in auction for s in (x.get("sent") or []) if isinstance(s, list) and len(s) >= 4]
    rejects = [s for s in sent if s[3] >= 400]
    return {"run": run.name, "http_rows": len(http), "auction_decisions": len(auction),
            "bid_http": quantiles([x["ms"] for x in posts]),
            "decision_total_ms": quantiles([x["total_ms"] for x in auction if isinstance(x.get("total_ms"),(int,float))]),
            "decision_compute_ms": quantiles([x["compute_ms"] for x in auction if isinstance(x.get("compute_ms"),(int,float))]),
            "deadline_margin_ms": quantiles(margins),
            "sent_requests": len(sent), "bid_http_rejects": len(rejects),
            "reject_statuses": {str(k): sum(s[3] == k for s in rejects) for k in sorted({s[3] for s in rejects})},
            "observable_nonpositive_deadline_margins": sum(m <= 0 for m in margins),
            "clock_skew_measured": False,
            "unobservable": ["server receipt time", "client/server clock offset", "whether an unsent bid would have won"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help="live run directory; repeat to compare")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = [summarize(Path(p)) for p in args.run]
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "runs": rows}
    out.write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__": main()
