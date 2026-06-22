# Blackjack CLI

A polished command-line Blackjack game written in Python. The game includes
bankroll management, validated betting, ace-aware scoring, dealer behaviour,
natural blackjack payouts, and end-of-session statistics.

## Features

- Single-deck Blackjack gameplay
- Robust ace handling for hard and soft hands
- Dealer stands on all 17s
- Natural blackjack pays 3:2
- Validated betting with a running bankroll
- Session summary with win/loss/push record and win rate
- Typed, object-oriented Python code using dataclasses

## Run

```bash
python blackjack.py
```

## Possible Improvements

- Add unit tests for scoring and round settlement
- Add support for split, double down, and insurance
- Persist high scores or session history
- Add a simple graphical interface
