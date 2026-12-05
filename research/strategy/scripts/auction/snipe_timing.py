"""Q5: last-second sniping under the real mechanics.

Facts used (AuctionService.java / SimulationEngine.java / AuctionBidLimiter.java):
  * a bid is accepted iff clock.instant() at acceptance < round endTime
    (ensureBeforeDeadline is checked twice, the second time right before save);
    deadlines never extend;
  * auction state is broadcast by auctionTick every 250 ms and only when a
    round's snapshot changed -> a rival learns of our bid 0..250 ms after it
    is accepted (+ SSE delivery);
  * 500 ms per-team cooldown, consumed even by rejected attempts;
  * a leading team cannot raise its own bid (ALREADY_LEADING).

We send our final bid at (our estimate of) endTime - delta. It lands after the
uplink latency + server processing. A reactive rival can answer only if it
learns of our bid (next 250 ms poll + downlink + think time) and its answer
is accepted before endTime.

Output: P(our bid accepted), P(rival can still answer), P(win) per delta for
several network profiles; recommended delta.

Run: python snipe_timing.py
"""
from __future__ import annotations

import random

PROFILES = {
    # name: (one-way median ms, one-way jitter sd ms, heavy-tail prob, tail extra ms, clock-offset error sd ms)
    "localhost": (1.0, 0.5, 0.001, 20, 2),
    "LAN / same DC": (5.0, 2.0, 0.005, 40, 5),
    "cloud (RTT~60ms)": (30.0, 8.0, 0.01, 120, 10),
    "wifi/hotspot (RTT~120ms)": (60.0, 25.0, 0.03, 300, 25),
}
PROC = (3.0, 15.0)        # server processing before acceptedAt (filters, DB lock), uniform ms
RIVAL_THINK = (2.0, 30.0)  # rival bot reaction time once the SSE event arrives, uniform ms
POLL_MS = 250


def lat(rng, prof):
    med, sd, ptail, tail, _ = prof
    x = max(0.2, rng.gauss(med, sd))
    if rng.random() < ptail:
        x += rng.expovariate(1 / tail)
    return x


def sim(delta, prof, rival_prof, rng, n=20000):
    acc = resp = 0
    for _ in range(n):
        off_err = rng.gauss(0, prof[4])
        send = -delta + off_err              # relative to endTime (server clock)
        t_acc = send + lat(rng, prof) + rng.uniform(*PROC)
        if t_acc >= 0:
            continue
        acc += 1
        # rival sees it on the next poll after acceptance (poll phase uniform)
        poll_phase = rng.uniform(0, POLL_MS)
        seen = t_acc + poll_phase + lat(rng, rival_prof)
        t_rival = seen + rng.uniform(*RIVAL_THINK) + lat(rng, rival_prof) + rng.uniform(*PROC)
        if t_rival < 0:
            resp += 1
    return acc / n, (resp / acc if acc else 0.0)


def main():
    rng = random.Random(11)
    deltas = [20, 40, 60, 80, 100, 150, 200, 250, 300, 400, 500, 700, 1000, 1500]
    for name, prof in PROFILES.items():
        print(f"\n### our network: {name}; rival on the same network")
        print("| delta (ms before deadline) | P(accepted) | P(rival can answer) | P(win vs reactive rival) |")
        print("|---|---|---|---|")
        best = (0, None)
        for d in deltas:
            pa, pr = sim(d, prof, prof, rng)
            pw = pa * (1 - pr)
            best = max(best, (pw, d))
            print(f"| {d} | {pa:.4f} | {pr:.4f} | {pw:.4f} |")
        print(f"best delta ~ {best[1]} ms (P(win)={best[0]:.4f})")
    print("\nNote: a rival that is already leading cannot raise its bid, and a rival that bid in the")
    print("last 500 ms is in cooldown, so the real P(rival can answer) is <= the value above.")


if __name__ == "__main__":
    main()
