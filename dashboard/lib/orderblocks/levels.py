"""Key price levels for the chart: resistance, support and liquidity.

Drawn on the chart only, never part of the score. The swing rule is the same
one ``core.find_order_blocks`` uses, so the levels sit on the turning points
the detector already works from; ``core.py`` itself is left untouched.
"""
from __future__ import annotations

import pandas as pd


def swing_points(df: pd.DataFrame, k: int = 3) -> tuple[list[float], list[float]]:
    """Prices of confirmed swing highs and lows, in bar order.

    Bar ``p`` is a swing high when its High is the maximum of the k bars
    either side (mirror for lows). Only bars with k bars after them count,
    so the newest k bars can't be swings yet: no look-ahead.
    """
    h = df["High"].to_numpy()
    lo = df["Low"].to_numpy()
    highs: list[float] = []
    lows: list[float] = []
    for p in range(k, len(df) - k):
        if h[p] == h[p - k : p + k + 1].max():
            highs.append(float(h[p]))
        if lo[p] == lo[p - k : p + k + 1].min():
            lows.append(float(lo[p]))
    return highs, lows


def key_levels(df: pd.DataFrame, structure: str | None, k: int = 3) -> dict[str, float | None]:
    """Resistance, support and liquidity relative to the last close.

    - resistance: nearest swing high above the price
    - support:    nearest swing low below the price
    - liquidity:  the next swing beyond the level the structure leans on:
                  below support (bullish / no structure), above resistance
                  (bearish), where resting stops tend to sit.
    A level with no swing to anchor it is ``None``.
    """
    price = float(df["Close"].iloc[-1])
    highs, lows = swing_points(df, k)

    above = sorted(x for x in set(highs) if x > price)
    below = sorted((x for x in set(lows) if x < price), reverse=True)
    resistance = above[0] if above else None
    support = below[0] if below else None

    if structure == "bear":
        liquidity = above[1] if len(above) > 1 else None
    else:
        liquidity = below[1] if len(below) > 1 else None

    return {"resistance": resistance, "support": support, "liquidity": liquidity}
