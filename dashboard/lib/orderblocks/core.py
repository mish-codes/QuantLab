"""Indicators, order-block detection and scoring. Pure pandas/numpy, no I/O."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- indicators
def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["Close"].shift()
    tr = pd.concat(
        [df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def adx(df: pd.DataFrame, n: int = 14) -> pd.Series:
    up = df["High"].diff()
    dn = -df["Low"].diff()
    plus_dm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    a = atr(df, n).replace(0, np.nan)
    pdi = 100 * plus_dm.ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * minus_dm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def relative_volume(df: pd.DataFrame, lookback_days: int = 20) -> float:
    """Today's volume so far vs the average volume over the same number of
    bars on previous days (time-of-day matched)."""
    days = df.index.normalize()
    today = days[-1]
    m = int((days == today).sum())
    today_vol = df.loc[days == today, "Volume"].sum()
    prev = [
        g["Volume"].iloc[:m].sum()
        for d, g in df[days < today].groupby(days[days < today])
    ][-lookback_days:]
    prev = [v for v in prev if v > 0]
    if not prev or today_vol <= 0:
        return np.nan
    return float(today_vol / np.mean(prev))


# -------------------------------------------------------------- order blocks
@dataclass
class OrderBlock:
    kind: str          # "bull" | "bear"
    top: float
    bottom: float
    start: pd.Timestamp  # the OB candle
    created: pd.Timestamp  # bar that broke structure
    status: str = "fresh"  # fresh | tested | broken
    end: pd.Timestamp | None = None  # when broken


def find_order_blocks(df: pd.DataFrame, k: int = 3, search: int = 10):
    """Swing-structure order blocks.

    A swing high/low is a pivot with k bars either side (confirmed k bars
    later, so no look-ahead). When a close breaks the latest swing high we
    have a bullish break of structure: the bullish OB is the last bearish
    candle at/before the lowest low of the move. Mirror for bearish.
    Bullish OB is broken when a later close is below its bottom, tested when
    a later low trades into it (mirror for bearish).

    Returns (blocks, structure) where structure is the direction of the last
    break: "bull", "bear" or None.
    """
    o, h, l, c = (df[x].to_numpy() for x in ("Open", "High", "Low", "Close"))
    idx = df.index
    n = len(df)
    blocks: list[OrderBlock] = []
    swing_hi = swing_lo = None  # (bar, price), unbroken
    structure = None

    for t in range(n):
        p = t - k
        if p >= k:
            if h[p] == h[p - k : t + 1].max():
                swing_hi = (p, h[p])
            if l[p] == l[p - k : t + 1].min():
                swing_lo = (p, l[p])

        if swing_hi and c[t] > swing_hi[1]:
            lo = swing_hi[0] + int(np.argmin(l[swing_hi[0] : t + 1]))
            j = next((i for i in range(lo, max(lo - search, -1), -1) if c[i] < o[i]), lo)
            blocks.append(OrderBlock("bull", h[j], l[j], idx[j], idx[t]))
            structure, swing_hi = "bull", None

        if swing_lo and c[t] < swing_lo[1]:
            hi = swing_lo[0] + int(np.argmax(h[swing_lo[0] : t + 1]))
            j = next((i for i in range(hi, max(hi - search, -1), -1) if c[i] > o[i]), hi)
            blocks.append(OrderBlock("bear", h[j], l[j], idx[j], idx[t]))
            structure, swing_lo = "bear", None

    # mitigation pass
    pos = {ts: i for i, ts in enumerate(idx)}
    for b in blocks:
        after = slice(pos[b.created] + 1, n)
        if b.kind == "bull":
            brk = np.nonzero(c[after] < b.bottom)[0]
            touched = l[after] <= b.top
        else:
            brk = np.nonzero(c[after] > b.top)[0]
            touched = h[after] >= b.bottom
        if brk.size:
            b.status, b.end = "broken", idx[pos[b.created] + 1 + brk[0]]
        elif touched.any():
            b.status = "tested"
    return blocks, structure


# ------------------------------------------------------------------- scoring
def analyse(df: pd.DataFrame, roc_bars: int = 8) -> dict | None:
    """Per-stock metrics. df = OHLCV with a DatetimeIndex (one interval)."""
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    if len(df) < 100:
        return None
    blocks, structure = find_order_blocks(df)
    price = float(df["Close"].iloc[-1])
    a = float(atr(df).iloc[-1])
    live = [b for b in blocks if b.status != "broken" and b.kind == structure]

    dist = np.nan
    nearest = None
    for b in live:
        if b.kind == "bull":
            d = 0.0 if price <= b.top else (price - b.top) / a
        else:
            d = 0.0 if price >= b.bottom else (b.bottom - price) / a
        if np.isnan(dist) or d < dist:
            dist, nearest = d, b

    return {
        "price": price,
        "structure": structure,
        "adx": float(adx(df).iloc[-1]),
        "roc_pct": 100 * (price / float(df["Close"].iloc[-1 - roc_bars]) - 1),
        "relvol": relative_volume(df),
        "atr": a,
        "live_obs": len(live),
        "ob_top": nearest.top if nearest else np.nan,
        "ob_bottom": nearest.bottom if nearest else np.nan,
        "ob_status": nearest.status if nearest else None,
        "dist_atr": dist,
        "last_bar": df.index[-1],
    }


def rank(table: pd.DataFrame, min_adx: float = 20) -> pd.DataFrame:
    """Score 0-100 within one market: 40% relative volume, 30% momentum in the
    direction of structure, 30% trend strength. Choppy (ADX below min_adx) or
    momentum against structure scores 0."""
    t = table.copy()
    sign = np.where(t["structure"] == "bear", -1, 1)
    t["aligned_mom"] = t["roc_pct"] * sign
    pct = lambda s: s.rank(pct=True)
    raw = 0.4 * pct(t["relvol"].fillna(1.0)) + 0.3 * pct(t["aligned_mom"]) + 0.3 * pct(t["adx"])
    t["score"] = (100 * raw).round(0)
    dead = (t["adx"] < min_adx) | (t["aligned_mom"] <= 0) | t["structure"].isna()
    t.loc[dead, "score"] = 0
    t["near_ob"] = t["dist_atr"] <= 1.0
    return t.sort_values("score", ascending=False)
