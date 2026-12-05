## Decisions

**D1. Sizes.** Token projection 44 to d=128, 2 transformer layers, 4 heads, pre-norm; attention
pooling with a learned query gives context c (128). Router: c to K logits, softmax with temperature
(config, default 1.0). About 0.5M encoder parameters plus K experts of about 0.8M each.

**D2. Mixture of probabilities, not logits.** Mixing probabilities keeps each expert's behavior
intact (a one-hot router plays exactly that expert); log-probs via logsumexp(log w + log p_k).

**D3. Upcycling = load trained experts.** Experts come from `train-strategy-experts`, already
specialized, so no symmetry breaking is needed (the risk of identical copies does not apply).

**D4. Load balancing.** `L_bal = K * sum_k f_k * P_k` (Switch-style) on the batch mean weights,
coefficient 0.01 by default, to avoid collapse onto one expert.

**D5. Auxiliary heads** read the per-token encoder outputs: rival tokens for next-event and style,
the chosen store token plus a scalar bid for P(win).

**D6. Combinations** are config lists of expert names; the model takes any K from 2 to 16.
