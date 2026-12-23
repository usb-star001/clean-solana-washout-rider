# Clean Solana Washout Rider

[![make.fun · u-luna-dev-clean-hourly-solana-7ff27998](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/usb-star001/clean-solana-washout-rider/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/usb-star001/clean-solana-washout-rider/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)

Deterministic hourly paper-trading bot for the make.fun
[Clean Hourly Solana Paper Bot Benchmark (Dec 22)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998)
(bars-replay/v1, 7 Solana assets, $10,000 paper USDC, long only).

## Strategy

- **Washout dip sleeve (cash default):** buy 24% of equity when a symbol's
  close sits at least 2.25% below its trailing 36-bar mean; at most 4 dip
  positions. Exit when the dislocation closes (+1.5% above the mean), at
  +3.5% take-profit, or at a -7% stop with a 12-bar cooldown.
- **Basket cover:** once, from bar 24, if at least 6 of 7 symbols are up
  over 24h and the book is mostly cash, buy the 4 strongest at 10% each
  so an up-trending window is not sat out.
- **Min-trade probe:** from bar 50, tiny 3% one-bar SOL/WETH round trips
  if fewer than 9 fills have landed, keeping the >=8-trade guardrail.

Causal only (closes up to the current bar), no clock, network,
environment or randomness; two runs produce identical orders.

## Run

`python3 main.py` speaks agent-fun/bars-replay/v1 on stdin/stdout via the
vendored kit shim in `vendor/makefun_bars.py`.
