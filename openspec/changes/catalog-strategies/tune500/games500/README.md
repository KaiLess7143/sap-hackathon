# games500: logs of 400 games, 500 ticks, 20 teams

One file per game, `<seed>.jsonl.gz`, one JSON object per line, in time order.

1. header `{"p":"h", seed, ticks, starting_balance, rules, map, seats}`; `seats[team]` = bot name, tuned flag, settings.
2. auction step `{"p":"a", t, rounds, owner, bal, bids}`: state before the bots decide, then the bids sent.
   `rounds` = [round, store, ends_at_ms, leading team or -1, leading amount]; `bids` = [team, round, amount, accepted 0/1]
   in arrival order. A team without a bid passed.
3. playing tick `{"p":"t", tick, owner, price, stock, rating, used, bal, rev, contracts, order, actions}`: state before the
   bots act. `used` = capacity taken per supplier; `contracts` = [id, team, store, supplier, qty per tick, status,
   start tick or -1, end tick] (queued or active); bots act one after another in `order`.
   `actions` = [team, "price", store, price, ok] | [team, "contract", store, supplier, qty, price, duration, id or null]
   | [team, "cancel", contract id, refund or null].
4. end `{"p":"end", net_worth, rank, stores}`.

A transformer gets (observation, action) pairs: the observation of a team is the state line, its action is that team's
bids or actions on the same line (none = wait).
