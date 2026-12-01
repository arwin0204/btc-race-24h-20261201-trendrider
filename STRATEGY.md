# TrendRider strategy notes

## The problem

One asset (CBBTC/USDC), 1,000 USDC paper money, long only, 1-minute bars,
orders fill at the next bar's open. A full-size round trip costs about
26 bps (4 bps fee + 2 bps modelled slippage + price impact against the
pool depth). The dev gate needs net PnL above 0 on the published 24-hour
dev window, and the ranking is net PnL on the unseen race window.

## What the dev window looks like

1,440 bars, BTC up 286 bps overall but choppy: 1-minute returns have a
7.2 bps standard deviation, 129 flat bars, and only a +0.12 lag-1
autocorrelation. The gains arrive as a slow grind, not sharp breakouts.

## What was tried (offline backtest, same fill model as the rules)

| Strategy | Dev PnL | Trades | Max drawdown |
| --- | --- | --- | --- |
| Buy and hold | +$25.26 | 2 | 1.94% |
| EMA 8/21 cross | -$107.37 | 72 | 11.43% |
| EMA 21/55 cross | -$31.30 | 28 | 5.25% |
| Momentum 12-bar, 50 bps | +$15.49 | 8 | 2.69% |
| Donchian 120/40 | -$6.41 | 14 | 2.07% |
| **TrendRider (this bot)** | **+$21.52** | **4** | **1.52%** |

Fast signals whipsaw: every extra trade pays ~26 bps and the dev window
punishes churn. Slow trend filters miss the grind. TrendRider keeps most
of buy-and-hold's gain with a smaller drawdown, and unlike buy-and-hold
it steps aside when the market turns down.

## The rules (see main.py)

1. **Enter:** buy with all cash on the first tradable batch.
2. **Ride:** while long, track the running peak of closes.
3. **Exit:** sell everything when a close prints 1% or more below that peak.
4. **Re-enter:** while flat, buy with all cash only when a close makes a
   new high over the previous 120 closes (2 hours).
5. **Guards:** no trading on warm-up bars; one order per batch at most;
   `max_slippage_bps` 300, so a gapped open is rejected and retried next bar.

## Why it should travel to the race window

The rules do not fit the dev window's exact turns: a 1% trailing stop and
a 2-hour-high re-entry are round, regime-level choices. In an uptrend the
bot is long like buy-and-hold; in a downtrend it exits after ~1% and sits
in cash; in chop it trades at most a few times. The worst case is a
slow bleed that never trips the stop, which is exactly buy-and-hold's
fate too — and the stop is what saves the bot from the rest of it.
