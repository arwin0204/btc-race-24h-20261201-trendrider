"""TrendRider: a cbBTC trend bot for make.fun's btc-race-24h-20261201-1800.

Strategy (decided on each 1-minute bar close, filled at the next bar's open):
  1. Enter long with all cash on the first tradable batch.
  2. While long, track the running peak of closes; exit everything when the
     close falls 1% or more below that peak (a trailing stop that caps the
     loss on a falling day to about 1% plus round-trip costs).
  3. While flat (after the first exit), re-enter with all cash only when the
     close makes a new 120-bar high, so a resumed uptrend is ridden and
     sideways chop is sat out.
  4. Never trade during warm-up bars; never send more than one order a batch.

Why this shape: the dev window grinds up with sharp pullbacks, so fast
EMA crosses whipsaw and bleed fees (about 26 bps a round trip), while a
buy-and-hold captures the drift but gives it all back on a down day. This
bot behaves like buy-and-hold in an uptrend, steps aside after a 1% draw
from the peak, and only climbs back in on a fresh 2-hour high. On the dev
window it keeps most of buy-and-hold's gain with a smaller drawdown.

All arithmetic is integer arithmetic on the harness's price units, the
history is only the closes the harness sent, and nothing reads the clock,
the environment, or any randomness, so two runs produce the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
# Trailing stop: sell when close <= peak * 99 // 100 (1% below the peak).
STOP_KEEP_BPS = 9900
# Re-entry lookback: a new high over the previous 120 closes (2 hours).
REENTRY_BARS = 120
# Slippage guard: a fill more than 3% away from the latest close is
# rejected by the replay, and the bot simply retries on the next bar.
MAX_SLIPPAGE_BPS = 300


class TrendRider:
    """State for one run: closes seen, running peak, whether we ever held."""

    def __init__(self):
        self.closes = []
        self.peak = None
        self.ever_held = False

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        holding = state.positions.get(SYMBOL)
        if holding is not None:
            self.ever_held = True
        if holding is not None and holding.qty > 0:
            if self.peak is None or close > self.peak:
                self.peak = close
            if close * 10000 <= self.peak * STOP_KEEP_BPS:
                # Do not clear the peak here: if this sell is rejected
                # (a gapped open past max_slippage_bps) the next batch
                # still holds, and the stop must stay armed at the same
                # peak instead of re-arming from the lower close.
                return [
                    {
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": holding.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                ]
            return []
        # Flat: the peak only matters while holding, so drop it. A fresh
        # buy below re-arms it at the entry close.
        self.peak = None
        # First entry is immediate; later entries need a fresh high.
        if not self.ever_held:
            if state.cash < 1000000:
                return []
            self.peak = close
            return [
                {
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": state.cash,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            ]
        if len(self.closes) > REENTRY_BARS:
            previous_high = max(self.closes[-REENTRY_BARS - 1 : -1])
            if close >= previous_high and state.cash >= 1000000:
                self.peak = close
                return [
                    {
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": state.cash,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                ]
        return []


def main():
    bot = TrendRider()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
