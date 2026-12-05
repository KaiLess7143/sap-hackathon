# Design

The simulator records only observable auction highs at its virtual poll,
public leaderboard balances and revenue, and supplier used capacity for the
last five ticks. Rival summaries use stable team-id order and fixed padding.
The observation version changes so old checkpoints fail clearly; they remain
available for comparison through the pre-memory evaluator.

PLAYING action order is shuffled with the episode RNG each tick. Evaluation
uses paired seeds, a conservative rank on ties, seat rotations and at least
50 episodes for the final comparison, with at least ten player teams. Opponent styles are separate rule bots.
We keep some styles out of training to measure generalization.

The Go competition bot stays unchanged until the selected policy passes a
full official-server match comparison.
