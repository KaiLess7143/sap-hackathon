# Spec Delta

## Purpose
Run the selected agent on the real server without risking disqualification.

## ADDED Requirements

### Requirement: v6 agents play live
`live.py play --bot moe:<path>` and `--bot expert:<path>` SHALL load a validated v6 checkpoint and
act through `interface.py` on `LiveEngine`.

#### Scenario: Local server game
- **WHEN** a MoE plays a 4-team match on the local server
- **THEN** it wins a store, sends no rejected request other than BID_TOO_LOW/ROUND_EXPIRED, and finishes

### Requirement: Safe fallback
The bot SHALL switch to the champion rule bot for the rest of the game on a capacity error, a model
exception, or two consecutive decisions that miss their deadline.

#### Scenario: Oversized map
- **WHEN** the map has 40 stores
- **THEN** the log says "fallback: champion" and the game continues with the rule bot

### Requirement: Selection rule
A learned agent SHALL be entered only if it beats the best rule bot on mean net worth, qualifying in
every game, on unused seeds, held-out styles, and at least 3 real-server games with 10-second rounds.

#### Scenario: Rule bot wins the selection
- **WHEN** any of the three checks fails
- **THEN** the report names the rule bot as the entry
