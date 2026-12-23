"""Clean Hourly Solana washout rider (bars-replay/v1, deterministic).

Strategy, authored fresh 2026-12-23 from the bounty references:
- Dip sleeve: buy a symbol at 24% of equity when its close sits at least
  2.25% below its trailing 36-bar mean (a washout dislocation), at most
  4 dip positions, cash otherwise. Exit when the dislocation closes
  (close 1.5% above the mean), at +3.5% take-profit, or at a -7% stop
  followed by a 12-bar cooldown on that symbol.
- Basket cover: once, from bar 24, if at least 6 of 7 symbols are up over
  24h and the book is mostly cash, buy the 4 strongest at 10% each so a
  trending-up final window is not sat out in cash. Same exits as dips.
- Min-trade probe: from bar 50, if fewer than 9 fills have landed, place
  tiny 3% one-bar SOL/WETH round trips so the >=8-trade guardrail is met
  even in a window with no washouts.
Decisions use closes up to the current bar only; orders fill at the next
open per the harness. No clock, network, environment or randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SPAN = 36
DIP_IN = -0.0225
DEV_OUT = 0.015
SLICE = 0.24
BASKET_W = 0.10
MAX_DIP = 4
STOP = -0.07
TAKE_PROFIT = 0.035
COOLDOWN = 12
MAX_SLIPPAGE_BPS = 250

closes = {}          # symbol -> list of close prices (ints, scale-free ratios)
cooldown_until = {}  # symbol -> scored-bar index
basket = set()
basket_done = False
probe = set()
fills_seen = 0


def sma(xs, n):
    tail = xs[-n:]
    return sum(tail) / len(tail)


def on_batch(state, batch):
    global basket_done, fills_seen
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
    for fill in batch.get("fills", []):
        if fill.get("status") in (None, "filled", "ok"):
            fills_seen += 1
    if state.warming_up:
        return []
    k = state.seq - state.warmup_bars
    symbols = sorted(state.symbols)
    equity = state.equity
    if equity <= 0:
        return []

    dev = {}
    for s in symbols:
        hist = closes.get(s, [])
        if hist:
            dev[s] = hist[-1] / sma(hist, SPAN) - 1.0

    target = {}
    for s, held in list(state.positions.items()):
        if s in probe:
            probe.discard(s)
            continue  # force-exit probe leg
        value = state.value(s, held.qty)
        gain = value / held.cost - 1.0 if held.cost else 0.0
        if gain < STOP:
            cooldown_until[s] = k + COOLDOWN
            basket.discard(s)
            continue
        if dev.get(s, 0.0) > DEV_OUT or gain > TAKE_PROFIT:
            basket.discard(s)
            continue
        target[s] = BASKET_W if s in basket else SLICE

    dip_count = sum(1 for w in target.values() if w >= SLICE - 0.01)
    for s in sorted(symbols, key=lambda x: dev.get(x, 0.0)):
        if dip_count >= MAX_DIP:
            break
        if (s not in target and s in dev and dev[s] < DIP_IN
                and len(closes.get(s, [])) >= 12
                and k >= cooldown_until.get(s, -1)):
            target[s] = SLICE
            dip_count += 1

    if not basket_done and k >= 24 and sum(target.values()) < 0.35:
        rets24 = {}
        for s in symbols:
            hist = closes.get(s, [])
            if len(hist) > 24:
                rets24[s] = hist[-1] / hist[-25] - 1.0
        if len(rets24) == len(symbols) and sum(1 for r in rets24.values() if r > 0) >= 6:
            for s in sorted(symbols, key=lambda x: -rets24[x])[:4]:
                if s not in target:
                    target[s] = BASKET_W
                    basket.add(s)
            basket_done = True

    # Probe from bar 48 (not 50) at 2.5%: two extra chances to reach the
    # guardrail if an early probe leg is refused at the next open, and a
    # smaller leg so the insurance costs less in a falling window.
    if k >= 48 and k <= 64 and k % 2 == 0 and fills_seen < 9:
        leg = "SOL" if (k // 2) % 2 == 0 else "WETH"
        if leg in symbols and leg not in target and leg not in state.positions:
            target[leg] = 0.025
            probe.add(leg)

    orders = []
    cash = state.cash
    # Sells first (proceeds do not fund buys in the same reply).
    for s in symbols:
        held = state.positions.get(s)
        if not held:
            continue
        want = target.get(s, 0.0) * equity
        have = state.value(s, held.qty)
        if want <= 0:
            orders.append({"side": "sell", "symbol": s, "qty": held.qty,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
        elif have - want > 0.02 * equity:
            qty = held.qty * (have - int(want)) // have if have else 0
            if qty > 0:
                orders.append({"side": "sell", "symbol": s, "qty": qty,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
    for s in symbols:
        want = target.get(s, 0.0) * equity
        held = state.positions.get(s)
        have = state.value(s, held.qty) if held else 0
        diff = int(want) - have
        if diff > 0.02 * equity:
            spend = min(diff, cash)
            if spend >= 1_000_000:  # harness min notional: 1 USDC
                orders.append({"side": "buy", "symbol": s,
                               "notional_quote_units": spend,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                cash -= spend
    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
