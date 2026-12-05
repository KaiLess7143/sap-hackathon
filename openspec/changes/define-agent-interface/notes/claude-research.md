# Follow-up from Victor's research (open, task 7)

The research's champion uses three moves the v6 action space cannot express yet:
1. **Shield price (S7):** price at or above the reservation price while the shelf is empty.
   Add price choice 32 = ceil(R) (demand is zero). `N_PRICE` becomes 33.
2. **Refund cycle (S4):** cancel each contract at `endTick - 1`. The cancel choice must target the
   live contract of this store **closest to its end**, not the oldest by submission.
3. **Snipe timing (S9):** bids land at `deadline - delta`. The training env must offer an auction
   decision in the last second of a round (decision interval 250 ms there), not only every 1000 ms.

Still version 6 / action 1: nothing has been trained on the interface yet.
