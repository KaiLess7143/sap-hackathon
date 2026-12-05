"""Render benchmark CSV files as charts and a self-contained HTML report.

Usage::

    python -m bot.training.benchmark_report --input-dir artifacts/benchmark \
        --output-dir artifacts/benchmark/report

The exporter writes ``game_results.csv`` and ``summary.csv``.  This renderer
uses only the standard library plus matplotlib, so it remains useful on a
headless CUDA machine.
"""
from __future__ import annotations

import argparse
import csv
import html
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROFILES = {
    "PPO40": "PPO policy checkpoint trained with the original 20-player league.",
    "PPO_storefirst100": "PPO checkpoint trained with phase-normalized advantages and store-first opponents.",
    "discrete_expert": "Hand-coded auction and playing policy used as a deterministic control.",
    "strong_direct": "Direct high-population store heuristic with steady contracts.",
    "RL": "PPO policy: learns auction participation and contracts from observations.",
    "RL_ref": "Reference PPO checkpoint used as a control.",
    "strong": "Targets high population, usually two-zone stores; contracts a steady quantity.",
    "adaptive": "Crowded-lobby policy with one-zone fallback and urgent first-store bidding.",
    "high_bidder": "Adaptive store choice with an aggressive auction ceiling.",
    "price_cutter": "Strong store selection with a low shelf price to win demand.",
    "supplier_hoarder": "Premium supplier offers and near-capacity deliveries.",
    "multi_supplier": "Splits smaller deliveries across the three cheapest suppliers.",
    "style_switcher": "Starts with a low price, then raises margin after the market settles.",
    "sloppy": "Aggressive auction spending and delayed first pricing actions.",
    "heuristic": "Fixed bid fraction, supplier contracts, and a configurable price margin.",
    "control_strong_aux": "Auxiliary strong control that prioritizes large stores and qualification.",
}
for _i in range(1, 8):
    PROFILES[f"heuristic_H{_i}"] = f"Heuristic variant H{_i}: fixed bid fraction and price-margin configuration."


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row.setdefault("bot", row.get("candidate", "unknown"))
        row.setdefault("stores", row.get("team_store_count", row.get("store_count", "0")))
        row.setdefault("net_worth", row.get("final_net_worth", row.get("competitive_score", "0")))
        # Benchmark exporters have used both descriptive and compact names;
        # normalize them once so charts and tables remain zero-safe.
        row.setdefault("final_cash", row.get("cash_final", row.get("cash", "0")))
        row.setdefault("inventory_value", row.get("final_inventory_value", row.get("inventory", "0")))
        row.setdefault("contract_refund_value", row.get("refund_value", row.get("contract_refund", "0")))
        row.setdefault("auction_spend", row.get("total_auction_spend", row.get("auction_cost", "0")))
        row.setdefault("total_revenue", row.get("revenue", "0"))
    return rows


def load_summary(input_dir: Path, rows: list[dict[str, str]]) -> list[dict[str, float | str]]:
    """Use exporter summary when present, while tolerating older exports."""
    path = input_dir / "summary.csv"
    if not path.exists():
        return aggregate(rows)
    loaded = read_csv(path)
    return sorted([{k: (v if k == "bot" else f({k: v}, k)) for k, v in row.items()} for row in loaded],
                  key=lambda x: float(x.get("mean_net_worth", 0)), reverse=True)


def f(row: dict[str, str], key: str, default: float = 0.0) -> float:
    try:
        return float(row.get(key, ""))
    except (TypeError, ValueError):
        return default


def aggregate(rows: list[dict[str, str]]) -> list[dict[str, float | str]]:
    by_bot: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_bot.setdefault(row.get("bot", "unknown"), []).append(row)
    result = []
    for bot, games in by_bot.items():
        values = [f(r, "net_worth") for r in games]
        cash = [f(r, "final_cash") for r in games]
        inventory = [f(r, "inventory_value") for r in games]
        refunds = [f(r, "contract_refund_value") for r in games]
        auction = [f(r, "auction_spend") for r in games]
        revenue = [f(r, "total_revenue") for r in games]
        ranks = [f(r, "rank") for r in games]
        stores = [f(r, "stores") for r in games]
        qualified = [r.get("qualified", "").lower() in ("true", "1", "yes") for r in games]
        mean = sum(values) / len(values) if values else 0.0
        std = math.sqrt(sum((x - mean) ** 2 for x in values) / len(values)) if values else 0.0
        result.append({"bot": bot, "games": len(games), "mean_net_worth": mean,
                       "std_net_worth": std,
                       "mean_final_cash": sum(cash)/len(cash),
                       "median_final_cash": sorted(cash)[len(cash)//2],
                       "min_final_cash": min(cash), "max_final_cash": max(cash),
                       "mean_inventory_value": sum(inventory)/len(inventory),
                       "mean_contract_refund_value": sum(refunds)/len(refunds),
                       "mean_auction_spend": sum(auction)/len(auction),
                       "mean_total_revenue": sum(revenue)/len(revenue),
                       "mean_rank": sum(ranks) / len(ranks) if ranks else 0.0,
                       "qualification_rate": sum(qualified) / len(qualified) if qualified else 0.0,
                       "mean_stores": sum(stores) / len(stores) if stores else 0.0})
    return sorted(result, key=lambda x: float(x["mean_net_worth"]), reverse=True)


def save_summary(path: Path, summary: list[dict[str, float | str]]) -> None:
    fields = ["bot", "games", "mean_net_worth", "std_net_worth", "mean_final_cash",
              "median_final_cash", "min_final_cash", "max_final_cash",
              "mean_inventory_value", "mean_contract_refund_value", "mean_auction_spend",
              "mean_total_revenue", "mean_rank", "qualification_rate", "mean_stores"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(summary)


def chart_bars(summary: list[dict[str, float | str]], output: Path) -> None:
    labels = [str(x["bot"]) for x in summary]
    values = [float(x["mean_net_worth"]) / 1000 for x in summary]
    errors = [float(x["std_net_worth"]) / 1000 for x in summary]
    fig, ax = plt.subplots(figsize=(max(11, len(labels) * 0.65), 6))
    ax.bar(labels, values, yerr=errors, capsize=3, color="#3973ac", alpha=.88)
    ax.set_ylabel("Mean net worth (thousands; error bars = std dev)")
    ax.set_title("Benchmark performance by bot")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)


def chart_rates(summary: list[dict[str, float | str]], output: Path) -> None:
    labels = [str(x["bot"]) for x in summary]
    rates = [float(x["qualification_rate"]) * 100 for x in summary]
    ranks = [float(x["mean_rank"]) for x in summary]
    fig, (left, right) = plt.subplots(1, 2, figsize=(14, 5))
    left.bar(labels, rates, color="#2a9d8f")
    left.set_ylim(0, 105); left.set_ylabel("Qualified games (%)"); left.set_title("Store qualification")
    right.bar(labels, ranks, color="#e9c46a")
    right.set_ylabel("Mean rank (lower is better)"); right.set_title("Placement")
    for ax in (left, right):
        ax.tick_params(axis="x", rotation=55); ax.grid(axis="y", alpha=.25)
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)


def chart_cash_distribution(rows: list[dict[str, str]], output: Path) -> None:
    bots = sorted({r.get("bot", "unknown") for r in rows})
    values = [[f(r, "final_cash") for r in rows if r.get("bot", "unknown") == bot]
              for bot in bots]
    fig, ax = plt.subplots(figsize=(max(12, len(bots) * .65), 6))
    ax.boxplot(values, tick_labels=bots, showmeans=True, showfliers=True)
    ax.axhline(100_000, color="#b23a48", linestyle="--", linewidth=1, label="Starting balance")
    ax.set_ylabel("Final cash (currency units)"); ax.set_title("Cash remaining at game end by bot")
    ax.tick_params(axis="x", rotation=50); ax.grid(axis="y", alpha=.22); ax.legend()
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)


def chart_networth_composition(summary: list[dict[str, float | str]], output: Path) -> None:
    labels = [str(x["bot"]) for x in summary]
    cash = [float(x.get("mean_final_cash", 0))/1000 for x in summary]
    inventory = [float(x.get("mean_inventory_value", 0))/1000 for x in summary]
    refunds = [float(x.get("mean_contract_refund_value", 0))/1000 for x in summary]
    fig, ax = plt.subplots(figsize=(max(12, len(labels) * .65), 6))
    ax.bar(labels, cash, label="Final cash", color="#277da1")
    ax.bar(labels, inventory, bottom=cash, label="Inventory value", color="#90be6d")
    bottom = [a+b for a,b in zip(cash, inventory)]
    ax.bar(labels, refunds, bottom=bottom, label="Active contract refund", color="#f9c74f")
    ax.set_ylabel("Mean value (thousands)"); ax.set_title("What each agent kept at game end")
    ax.tick_params(axis="x", rotation=50); ax.grid(axis="y", alpha=.22); ax.legend()
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)


def chart_lines(rows: list[dict[str, str]], output: Path, field: str, title: str, ylabel: str) -> None:
    by_bot: dict[str, list[tuple[int, float]]] = {}
    for index, row in enumerate(rows):
        bot = row.get("bot", "unknown")
        seed_or_game = int(float(row.get("seed", index)))
        by_bot.setdefault(bot, []).append((seed_or_game, f(row, field)))
    fig, ax = plt.subplots(figsize=(13, 7))
    for bot, points in sorted(by_bot.items()):
        points.sort()
        ax.plot([p[0] for p in points], [p[1] for p in points], marker=".", linewidth=1.1, alpha=.72, label=bot)
    ax.set_title(title); ax.set_xlabel("Seed / game"); ax.set_ylabel(ylabel); ax.grid(alpha=.22)
    if len(by_bot) <= 20: ax.legend(ncol=2, fontsize=8)
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)


def chart_cumulative(rows: list[dict[str, str]], output: Path) -> None:
    by_bot: dict[str, list[float]] = {}
    for row in rows:
        by_bot.setdefault(row.get("bot", "unknown"), []).append(f(row, "net_worth"))
    fig, ax = plt.subplots(figsize=(13, 7))
    for bot, values in sorted(by_bot.items()):
        total = 0.0
        means = []
        for index, value in enumerate(values, 1):
            total += value
            means.append(total / index)
        ax.plot(range(1, len(means) + 1), means, linewidth=1.5, label=bot)
    ax.set_title("Cumulative mean net worth by game")
    ax.set_xlabel("Game index"); ax.set_ylabel("Cumulative mean net worth")
    ax.grid(alpha=.22); ax.legend(ncol=2, fontsize=8)
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)


def chart_by_map(rows: list[dict[str, str]], output: Path) -> bool:
    maps = sorted({row.get("map_id", "") for row in rows if row.get("map_id")})
    if len(maps) < 2:
        return False
    bots = sorted({row.get("bot", "unknown") for row in rows})
    fig, ax = plt.subplots(figsize=(max(12, len(bots) * .7), 7))
    width = .8 / len(maps)
    for j, map_id in enumerate(maps):
        means = []
        for bot in bots:
            values = [f(r, "net_worth") for r in rows if r.get("map_id") == map_id and r.get("bot") == bot]
            means.append(sum(values) / len(values) / 1000 if values else 0)
        positions = [i + (j - (len(maps)-1)/2) * width for i in range(len(bots))]
        ax.bar(positions, means, width=width, label=map_id)
    ax.set_xticks(range(len(bots)), bots, rotation=55, ha="right")
    ax.set_ylabel("Mean net worth (thousands)"); ax.set_title("Performance stratified by map")
    ax.legend(); ax.grid(axis="y", alpha=.22)
    fig.tight_layout(); fig.savefig(output, dpi=150); plt.close(fig)
    return True


def render_html(output: Path, summary: list[dict[str, float | str]], charts: list[str]) -> None:
    header = "<tr><th>Bot</th><th>Games</th><th>Mean net worth</th><th>Std dev</th><th>Mean final cash</th><th>Median final cash</th><th>Min–max cash</th><th>Inventory</th><th>Contract refund</th><th>Auction spend</th><th>Revenue</th><th>Mean rank</th><th>Qualification</th><th>Mean stores</th></tr>"
    body = "".join("<tr>" + "".join([
        f"<td>{html.escape(str(item['bot']))}</td>", f"<td>{int(item['games'])}</td>",
        f"<td>{float(item['mean_net_worth']):,.1f}</td>", f"<td>{float(item['std_net_worth']):,.1f}</td>",
        f"<td>{float(item.get('mean_final_cash', 0)):,.1f}</td>",
        f"<td>{float(item.get('median_final_cash', 0)):,.1f}</td>",
        f"<td>{float(item.get('min_final_cash', 0)):,.0f}–{float(item.get('max_final_cash', 0)):,.0f}</td>",
        f"<td>{float(item.get('mean_inventory_value', 0)):,.1f}</td>",
        f"<td>{float(item.get('mean_contract_refund_value', 0)):,.1f}</td>",
        f"<td>{float(item.get('mean_auction_spend', 0)):,.1f}</td>",
        f"<td>{float(item.get('mean_total_revenue', 0)):,.1f}</td>",
        f"<td>{float(item['mean_rank']):.2f}</td>", f"<td>{float(item['qualification_rate'])*100:.1f}%</td>",
        f"<td>{float(item['mean_stores']):.2f}</td>"]) + "</tr>" for item in summary)
    profiles = "".join(f"<tr><td><b>{html.escape(bot)}</b></td><td>{html.escape(PROFILES.get(bot, 'Profile supplied by benchmark roster.'))}</td></tr>" for bot in [str(x["bot"]) for x in summary])
    images = "".join(f'<h2>{Path(chart).stem.replace("_", " ").title()}</h2><img src="{html.escape(chart)}" loading="lazy">' for chart in charts)
    page = f"""<!doctype html><meta charset='utf-8'><title>SpiceRush benchmark</title>
<style>body{{font:15px system-ui;max-width:1400px;margin:2rem auto;color:#20242a}}table{{border-collapse:collapse;width:100%;margin:1rem 0 2rem}}td,th{{border:1px solid #ddd;padding:.45rem;text-align:left}}th{{background:#eef3f8}}img{{max-width:100%;border:1px solid #ddd;margin-bottom:1.5rem}}code{{background:#f2f2f2;padding:.15rem}}</style>
<h1>SpiceRush 20-player benchmark</h1><p>Generated from per-game CSV data. Net worth is shown separately from qualification; any bot without a store should be treated as ineligible.</p>
<h2>Benchmark summary</h2><table>{header}{body}</table><h2>Strategy profiles</h2><table><tr><th>Bot</th><th>Strategy</th></tr>{profiles}</table>{images}"""
    (output / "benchmark_report.html").write_text(page, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    source = args.input_dir / "games.csv"
    if not source.exists():
        source = args.input_dir / "game_results.csv"
    rows = read_csv(source)
    if not rows:
        raise SystemExit("game_results.csv is empty")
    summary = load_summary(args.input_dir, rows)
    save_summary(args.output_dir / "summary.csv", summary)
    charts = ["mean_net_worth.png", "qualification_and_rank.png", "final_cash_distribution.png",
              "net_worth_composition.png", "net_worth_by_seed.png", "rank_by_seed.png",
              "final_cash_by_seed.png", "cumulative_net_worth.png"]
    chart_bars(summary, args.output_dir / charts[0])
    chart_rates(summary, args.output_dir / charts[1])
    chart_cash_distribution(rows, args.output_dir / charts[2])
    chart_networth_composition(summary, args.output_dir / charts[3])
    chart_lines(rows, args.output_dir / charts[4], "net_worth", "Net worth by seed", "Net worth")
    chart_lines(rows, args.output_dir / charts[5], "rank", "Rank by seed", "Rank")
    chart_lines(rows, args.output_dir / charts[6], "final_cash", "Final cash by seed", "Final cash")
    chart_cumulative(rows, args.output_dir / charts[7])
    if chart_by_map(rows, args.output_dir / "map_stratified.png"):
        charts.append("map_stratified.png")
    render_html(args.output_dir, summary, charts)
    print(f"wrote {args.output_dir / 'benchmark_report.html'} ({len(rows)} games, {len(summary)} bots)")


if __name__ == "__main__":
    main()
