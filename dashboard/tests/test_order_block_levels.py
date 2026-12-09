"""Unit tests for the chart's key levels (resistance / support / liquidity).

Levels are drawn on the chart only; they are derived from the same swing rule
as the order-block detector and never feed the score.
"""
import inspect

import pandas as pd

from lib.orderblocks.levels import key_levels, swing_points

# k=1 zigzag: swing highs at 12, 14, 16; swing lows at 10, 12, 14.
HIGHS = [10, 12, 11, 14, 13, 16, 15, 15.5]
LOWS = [9, 11, 10, 13, 12, 15, 14, 14.5]


def _bars(last_close: float) -> pd.DataFrame:
    mid = [(h + lo) / 2 for h, lo in zip(HIGHS, LOWS)]
    close = mid[:-1] + [last_close]
    idx = pd.date_range("2026-12-08 09:30", periods=len(HIGHS), freq="15min")
    return pd.DataFrame(
        {"Open": mid, "High": HIGHS, "Low": LOWS, "Close": close, "Volume": 1000}, index=idx
    )


def test_swing_points_use_the_detector_rule():
    assert swing_points(_bars(14.8), k=1) == ([12, 14, 16], [10, 12, 14])


def test_bullish_levels():
    assert key_levels(_bars(14.8), "bull", k=1) == {
        "resistance": 16, "support": 14, "liquidity": 12,
    }


def test_bearish_liquidity_is_next_high_above_resistance():
    # Nothing above 16, so there is no bearish liquidity level here.
    assert key_levels(_bars(14.8), "bear", k=1)["liquidity"] is None


def test_no_structure_behaves_like_bullish():
    assert key_levels(_bars(14.8), None, k=1)["liquidity"] == 12


def test_new_high_has_no_resistance():
    levels = key_levels(_bars(17), "bull", k=1)
    assert levels["resistance"] is None
    assert levels["support"] == 14


def test_below_every_low_has_no_support_or_bull_liquidity():
    levels = key_levels(_bars(9.5), "bull", k=1)
    assert levels["support"] is None and levels["liquidity"] is None
    assert levels["resistance"] == 12


def test_bearish_levels_with_two_highs_above():
    assert key_levels(_bars(11.5), "bear", k=1) == {
        "resistance": 12, "support": 10, "liquidity": 14,
    }


def test_default_k_matches_detector():
    assert inspect.signature(key_levels).parameters["k"].default == 3
    assert inspect.signature(swing_points).parameters["k"].default == 3


def test_levels_are_plain_floats():
    levels = key_levels(_bars(14.8), "bull", k=1)
    assert all(type(v) is float for v in levels.values())
