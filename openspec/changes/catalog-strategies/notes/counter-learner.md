# counter-learner: `bot/training/rival_learner.py`

Online per-rival model, pure python, shared by simulator bots and live play. Interface as specified, plus extras: `note_value(store_id, value)` (needed to detect value-proportional caps), `done_bidding(team)`, and optional `cost` per rival in `on_tick` data.

What it estimates and how
- **Cap.** At round close, every bidder's last bid is an observation. A loser's last bid is a tight cap (it stopped raising); the winner's price is only a lower bound. Fixed-cap estimate = max of all observations. With >= 3 valued observations and CV(cap/value) < 0.25 and well below CV(cap), it switches to value-proportional (ratio x value, so it extrapolates to unseen stores). Confidence = n_eff/(n_eff+2) / (1+CV); n_eff counts tight obs 1, lower bounds 0.5. No closed round: max open bid x1.2 at confidence 0.1; nothing seen: (0, 0).
- **Cash / ownership.** `predicted_cap` is clamped to the rival's last known balance. A team at max_stores (2) is `done_bidding`; its silence is not used as cap evidence (only rounds it bid in count).
- **Step.** Median of (its bid - standing high bid) over its raises. **Late bidder:** >= 2 bids and >= 50% within 1000 ms of deadline.
- **Price rule** (per store series, 60 ticks): fixed (std <= 0.5), cost_plus (price/cost stable, only if caller supplies cost), undercut (price - min of other teams' prices has std <= 0.75 and < half the price std; value = offset), else unknown.
- **Stockout rate:** share of observed (store, tick) with stock 0.
- `to_dict`/`from_dict` are JSON-safe.

Limits: a winner never reveals its cap (only price), so a rival that always wins is under-estimated; the tight assumption fails for snipers outbid in the last ms; undercut needs another team's price in the same tick; cost_plus not inferable without costs; confidence is heuristic, not calibrated. Tests: `bot/training/tests/test_rival_learner.py` (8 pass on Colab CPU).
