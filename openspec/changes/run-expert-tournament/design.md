## Decisions

**D1. Stand-in experts.** Until trained experts exist, rule bots act as experts (same interface via
`InterfaceBot`), so the code is tested and ready.

**D2. Cost.** States sampled every 5th decision of the agent seat; K playouts each. Rule-bot playouts
run at about 25 games/s per core, so 2,000 states x 8 experts is about 10 minutes on 8 cores.

**D3. Label format.** Per state: flat, tokens, token mask, phase, and a vector of K final net worths;
the router target is softmax(net worth / tau) with tau = 2,000 by default.
