# Design

Load the existing `real-field/calibrated.py` as the source of the map, market-price sampling, rival styles, and auction rules. Construct the same 20-team calibrated game and stop immediately after its auction transitions to PLAYING. Clone that exact state for CPU and CUDA. Apply the same deterministic StrongBot PLAYING profiles and team order to both copies, then compare economic state and leaderboard at fixed intervals.

Keep the calibrated auction on CPU because it is sequential, event-driven, and small. Batch only the post-auction economic transitions across games. This matches the measured bottleneck: small PyTorch operations and per-tick dispatch currently outweigh the useful parallel work. Performance must be measured on the same roster, maps, seeds, and batch size against CPU multiprocessing before any speedup claim.

Run the matching CPU multiprocessing baseline before initializing CUDA, so worker processes never inherit an active CUDA context. Each CPU worker reconstructs its calibrated auction from the same seed and then plays the same StrongBot profiles. Compare full per-agent leaderboards against CUDA, not just average rewards.

The benchmark must state that calibrated auctions are based on real sale data while PLAYING opponents remain rule bots; it is not a full real-game prediction.
