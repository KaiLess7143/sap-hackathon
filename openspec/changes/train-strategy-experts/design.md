## Decisions

**D1. Data locally, gradients wherever cheapest.** Measured 2026-12-05: the simulator runs 25 games/s
per core with rule bots (77 games/s on the 8 local cores); a Colab T4 (1.32 units/h) has only 2 cores
but trains a 2x256 MLP at about 790k samples/s. Generate data locally; train BC on whichever is free
(local CPU torch if installed, else T4).

**D2. Playing decisions per owned store.** The expert's playing heads take the flat vector plus a
2-number slot one-hot (which owned store is being decided). Auction heads: store pointer (32) and
bid (12, masked per chosen store).

**D3. KL anchor.** A frozen copy of the BC expert gives the reference distribution per head; the KL
is summed over heads, masked choices excluded.

**D4. Rival roster for data and PPO.** Rule bots from `STYLES` (all kept strategies, sampled), plus
v5 PPO40 / PPO_storefirst100 / PPO_official_100 through `compare.PolicyBot`. Held-out styles listed
in `evaluate-candidates` never appear here.

**D5. Auction timing.** Decisions every 1000 ms, and every 250 ms in the last 1000 ms of a round
(snipe tactics, Victor's S9).

**D6. Input normalisation (added after the smoke test overfit to loss 0.0).** The flat vector mixes
scales (cash in tens of thousands, fractions near 0 to 1), and a smoke-test BC run drove the loss to
0.0, so the expert memorises instead of generalising. The BC step computes `flat_mean` and
`flat_std` (std floored to a small epsilon, constant features get std 1) on the training shards. Both
are stored in the checkpoint (as `state_dict` buffers, so a MoE checkpoint keeps every expert's) and applied inside `ExpertPolicy` before the first layer, so
every consumer (tournament, MoE, live) sees raw observations. Status: done (task 2.4): buffers on `ExpertPolicy`, persistent, identity until BC sets them.

**D7. `V6ExpertBot` (tournament adapter).** `experts/bot.py` defines `V6ExpertBot(checkpoint, team_id)`: it
loads and validates a v6 expert, encodes the observation with `interface.encode`, applies D6,
samples (or takes the argmax of) the masked heads, and emits v1 actions through `interface.apply_*`.
It exposes `team_id`, `decide_auction` and `act_playing`, which is what `tournament/common.py`
`load_expert` must return for `expert:<checkpoint>` participants. Constructor `V6ExpertBot(checkpoint, team_id, greedy=True, seed=0)`; greedy is the default, sampling uses a
torch generator seeded from `seed` and `team_id`. `load_expert` returns it. Status: done (task 2.5). Name clash to watch: `compare.ExpertBot`
(v5 discrete teacher, `expert_action`) is a different class.

## Risks

- A teacher with conversion error above 5% trains a worse expert; report it and keep going.
- PPO collapse: KL anchor plus entropy bonus; stop at the last checkpoint that passes the scenario.
- Acceptance runs (BC vs teacher, fine-tune vs BC) are deferred until real teachers exist; stand-in rule bots are not the final teachers.
- Earlier BC and PPO runs were not pushed and are lost; they must be repeated from `datagen.py` shards.
