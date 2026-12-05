# What the winning teams did: directives for our bots

Source: our full logs of 2 practice games on the hackathon server (20 teams, 40 stores, 14 zones, 500 ticks, 100k start).
Details: `game1-postmortem.md` and `top-teams-analysis.md` (this folder). Top 3 per game: G1 Andrei, Stefan 1, Anise House; G2 Nutmeg House, Clove House, Ioan 1.

## Directives (ranked by impact)
1. **Never run out of stock.** Supply ≥ demand × 1.15 every tick. Ratings then climb (3.2 → 4.6-4.8) and revenue per tick *rises* through the game (Andrei 11.5k → 17.2k). Our bots stocked out (shelves 11-300 of 400-600 used), ratings fell to 1.2-2.1 and revenue per tick halved. This is the biggest lever: auction spend is only 2-6% of the final score.
2. **Sign each contract once for the maximum duration and do not cancel or re-sign** (every cancel costs 20%). Our only bot that kept its rating, `rival_reader` (3.5), earned 2.4× Sniper's revenue.
3. **Buy a 2-zone anchor store.** All 7 top-3 teams held one, worth 240-270 (store value = Σ over its zones of zone population / stores in that zone). Their combined store value was 363-494, against 231-331 for ours.
4. **Pay about 35-55k for the anchor, never more than about 55-65k.** Overbidders finished badly (95k → 20th, 90k → 14th, 70k → 19th).
5. **Buy the second store late and cheap.** Winners took rounds 21-37 of 40, when rivals already had 2 stores or were short of cash (second 2-zone stores went for 6-26k). Pay at most about 10k for a 1-zone store under value 130.
6. **The two stores must not share zones**, or demand gets split (Clove overlapped and lost about 113 of value).
7. **Spend the starting cash.** In game 1 our bots kept the 100k and bought 1-zone stores for 1, which earned the least revenue of all 20 teams.
8. **Price at about 2× supplier cost** (about 40-43 against a supplier price of 18-24). Pricing was not our problem.
9. **Play every tick.** A wrong `--playing-ticks` (100 instead of 500) left our bots idle for 170 ticks and wrecked their ratings. The server does not publish the game length, so ask the organizers.

## Our results
- Game 1: `two_store` 19th (438,756), `champion` 20th (371,268). Winner Andrei: 3,272,438.
- Game 2 (5 bots, with the auction-cap and supply fixes): best 12th (1,320,739), the others 16th-19th.
