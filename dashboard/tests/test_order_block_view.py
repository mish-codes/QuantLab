"""Unit tests for the Order-Block page's view builders (cards, header, stats, chart)."""
import numpy as np
import pandas as pd
import pytest

from lib.orderblocks.view import (
    GREEN,
    RED,
    cards_html,
    chart_header_html,
    rank_label,
    stat_strip_html,
)

COLS = ["score", "price", "roc_pct", "relvol", "adx", "ob_status", "dist_atr",
        "ob_top", "ob_bottom", "live_obs", "structure"]


def _board() -> pd.DataFrame:
    rows = {
        "TSLA":   [89, 364.57, 1.39, 1.13, 33, "fresh", 2.58, 358.77, 357.73, 3, "bull"],
        "M&M.NS": [73, 2876.10, -0.88, 0.92, 22, "fresh", 2.80, 2901.00, 2890.50, 1, "bear"],
        "JPM":    [70, 311.53, 0.50, 1.89, 32, "tested", 2.51, 309.00, 307.80, 2, "bull"],
        "AAPL":   [40, 354.03, 0.46, 0.69, 44, "tested", 1.80, 350.10, 349.00, 1, "bull"],
    }
    return pd.DataFrame.from_dict(rows, orient="index", columns=COLS)


def _big_board(n: int = 15) -> pd.DataFrame:
    rows = {f"S{i:02d}": [99 - i, 100.0, 0.5, 1.0, 30, "fresh", 1.0, 99.0, 98.0, 1, "bull"]
            for i in range(n)}
    return pd.DataFrame.from_dict(rows, orient="index", columns=COLS)


class TestCards:
    def test_cards_rank_and_order(self):
        html = cards_html(_board(), "bull", 0)
        assert html.index(">01<") < html.index(">02<") < html.index(">03<")
        assert html.index("TSLA") < html.index("JPM") < html.index("AAPL")
        assert "+1.39%" in html and "2h" in html

    def test_side_header_counts_names(self):
        assert "Bullish (3)" in cards_html(_board(), "bull", 0)
        assert "Bearish (1)" in cards_html(_board(), "bear", 0)

    def test_card_bar_width_is_score(self):
        assert "width:89%" in cards_html(_board(), "bull", 0).replace(" ", "")

    def test_top_card_highlighted_in_side_colour(self):
        html = cards_html(_board(), "bull", 0).replace(" ", "")
        first, rest = html.split(">02<", 1)
        assert f"border:1pxsolid{GREEN}" in first
        assert f"border:1pxsolid{GREEN}" not in rest

    def test_bearish_cards_use_red(self):
        html = cards_html(_board(), "bear", 0)
        assert RED in html
        assert "-0.88%" in html

    def test_limit_caps_cards(self):
        assert cards_html(_big_board(15), "bull", 0).count("2h") == 10

    def test_empty_side_message(self):
        board = _board()
        html = cards_html(board[board["structure"] == "bull"], "bear", 50)
        assert "No bearish names at score ≥ 50" in html

    def test_symbols_are_escaped(self):
        html = cards_html(_board(), "bear", 0)
        assert "M&amp;M.NS" in html and "M&M.NS" not in html


class TestRankLabel:
    def test_rank_within_side(self):
        assert rank_label(_board(), "TSLA") == "#1 Bullish"
        assert rank_label(_board(), "JPM") == "#2 Bullish"
        assert rank_label(_board(), "M&M.NS") == "#1 Bearish"

    def test_not_on_board_is_unranked(self):
        assert rank_label(_board(), "ZZZ") == "Unranked"


class TestHeaderAndStats:
    def test_header_shows_price_move_and_badge(self):
        row = _board().loc["TSLA"]
        html = chart_header_html("TSLA", row, "#1 Bullish")
        assert "TSLA" in html and "364.57" in html and "+1.39%" in html and "#1 Bullish" in html

    def test_header_escapes_symbol(self):
        row = _board().loc["M&M.NS"]
        assert "M&amp;M.NS" in chart_header_html("M&M.NS", row, "#1 Bearish")

    def test_stat_strip_fields(self):
        html = stat_strip_html(_board().loc["TSLA"])
        for label in ("Score", "Rel. volume", "ADX", "OB status", "Distance (ATR)", "Live OBs"):
            assert label in html, label
        assert "1.13x" in html and "fresh" in html

    def test_stat_strip_handles_nan(self):
        row = _board().loc["TSLA"].copy()
        row["relvol"] = np.nan
        row["dist_atr"] = np.nan
        row["ob_status"] = None
        html = stat_strip_html(row)
        assert html.count("–") >= 3


def test_no_advice_wording():
    board = _board()
    row = board.loc["TSLA"]
    text = " ".join([
        cards_html(board, "bull", 0), cards_html(board, "bear", 0),
        cards_html(board.iloc[0:0], "bear", 50),
        chart_header_html("TSLA", row, rank_label(board, "TSLA")),
        stat_strip_html(row),
    ]).lower()
    for word in ("setup", "signal", "best trade", "entry", "exit"):
        assert word not in text, word


# ── level chart ──────────────────────────────────────────────────────
from lib.orderblocks.view import level_chart  # noqa: E402

LEVELS = {"resistance": 16.0, "support": 14.0, "liquidity": 12.0}


def _chart_bars(n: int = 40) -> pd.DataFrame:
    idx = pd.date_range("2026-12-08 09:30", periods=n, freq="15min", tz="America/New_York")
    close = np.linspace(14.2, 15.0, n)
    return pd.DataFrame({"Open": close, "High": close + 0.2, "Low": close - 0.2,
                         "Close": close, "Volume": 1000}, index=idx)


def _chart_row(**overrides) -> pd.Series:
    base = {"score": 80, "price": 15.0, "roc_pct": 0.8, "relvol": 1.1, "adx": 30,
            "ob_status": "fresh", "dist_atr": 1.2, "ob_top": 13.5, "ob_bottom": 13.2,
            "live_obs": 2, "structure": "bull"}
    base.update(overrides)
    return pd.Series(base, name="TEST")


def _texts(fig) -> list[str]:
    return [a.text for a in fig.layout.annotations]


def _rects(fig) -> list:
    return [s for s in fig.layout.shapes if s.type == "rect"]


class TestLevelChart:
    def test_candles_on_category_axis(self):
        fig = level_chart(_chart_bars(), _chart_row(), LEVELS)
        assert fig.data[0].type == "candlestick"
        assert fig.layout.xaxis.type == "category"

    def test_ob_band_uses_board_row(self):
        rects = _rects(level_chart(_chart_bars(), _chart_row(), LEVELS))
        assert len(rects) == 1
        assert (rects[0].y0, rects[0].y1) == (13.2, 13.5)

    def test_ob_label_text(self):
        fig = level_chart(_chart_bars(), _chart_row(), LEVELS)
        assert "Order block 13.20–13.50" in _texts(fig)

    def test_level_labels(self):
        texts = _texts(level_chart(_chart_bars(), _chart_row(), LEVELS))
        for t in ("Resistance 16.00", "Support 14.00", "Liquidity 12.00"):
            assert t in texts, t

    def test_missing_level_not_drawn(self):
        fig = level_chart(_chart_bars(), _chart_row(), {**LEVELS, "resistance": None})
        assert not any(t.startswith("Resistance") for t in _texts(fig))
        assert not any(s.type == "line" and s.y0 == 16.0 for s in fig.layout.shapes)

    def test_no_live_ob_no_band(self):
        fig = level_chart(_chart_bars(), _chart_row(ob_top=np.nan, ob_bottom=np.nan), LEVELS)
        assert _rects(fig) == []
        assert not any(t.startswith("Order block") for t in _texts(fig))

    def test_bearish_band_is_red(self):
        fig = level_chart(_chart_bars(), _chart_row(structure="bear"), LEVELS)
        assert "200,30,30" in _rects(fig)[0].fillcolor.replace(" ", "")

    def test_price_marker_on_last_close(self):
        fig = level_chart(_chart_bars(), _chart_row(), LEVELS)
        markers = [t for t in fig.data if t.type == "scatter"]
        assert markers and markers[0].y[-1] == pytest.approx(15.0)
        assert "15.00" in _texts(fig)

    def test_y_range_covers_levels(self):
        lo, hi = level_chart(_chart_bars(), _chart_row(), LEVELS).layout.yaxis.range
        assert lo < 12.0 and hi > 16.0

    def test_no_levels_at_all_still_renders(self):
        none = {"resistance": None, "support": None, "liquidity": None}
        fig = level_chart(_chart_bars(), _chart_row(ob_top=np.nan, ob_bottom=np.nan), none)
        lo, hi = fig.layout.yaxis.range
        assert lo < 14.0 and hi > 15.2

    def test_labels_have_a_backing_so_candles_dont_cut_through(self):
        fig = level_chart(_chart_bars(), _chart_row(), LEVELS)
        for a in fig.layout.annotations:
            assert a.bgcolor and "255,255,255" in a.bgcolor.replace(" ", ""), a.text

    def test_ob_label_does_not_overlap_price_label(self):
        """Price sitting in its order block (what the 'within 1 ATR' filter
        selects) used to stack the OB label on the price label at the right edge."""
        bars = _chart_bars_around(352.0, 358.6)  # ~8-point span: 0.17 apart is < 1 label
        row = _chart_row(price=358.6, ob_bottom=357.73, ob_top=358.77)
        levels = {"resistance": 362.0, "support": 357.70, "liquidity": 354.0}
        _assert_no_label_overlap(level_chart(bars, row, levels))

    def test_three_close_levels_do_not_overlap(self):
        bars = _chart_bars_around(350.0, 366.0)  # wide span: 0.3-0.4 apart is < 1 label
        levels = {"resistance": 358.80, "support": 358.40, "liquidity": 358.10}
        row = _chart_row(price=366.0, ob_bottom=351.0, ob_top=351.6)
        _assert_no_label_overlap(level_chart(bars, row, levels))


def _chart_bars_around(lo: float, hi: float, n: int = 52) -> pd.DataFrame:
    idx = pd.date_range("2026-12-08 09:30", periods=n, freq="15min", tz="America/New_York")
    close = np.linspace(lo, hi, n)
    return pd.DataFrame({"Open": close, "High": close + 0.15, "Low": close - 0.15,
                         "Close": close, "Volume": 1000}, index=idx)


def _assert_no_label_overlap(fig) -> None:
    """Approximate each label's pixel box (plot height and label height from
    view.py) and check no two labels on the same side of the chart overlap."""
    from lib.orderblocks.view import _LABEL_PX, _PLOT_PX
    lo, hi = fig.layout.yaxis.range
    ppu = _PLOT_PX / (hi - lo)
    boxes = []
    for a in fig.layout.annotations:
        base = (a.y - lo) * ppu + (a.yshift or 0)
        bottom = base if a.yanchor == "bottom" else base - _LABEL_PX
        side = "left" if a.x < 0.5 else "right"
        boxes.append((side, bottom, bottom + _LABEL_PX, a.text))
    for i, (s1, b1, t1, x1) in enumerate(boxes):
        for s2, b2, t2, x2 in boxes[i + 1:]:
            if s1 == s2:
                assert t1 <= b2 + 0.5 or t2 <= b1 + 0.5, f"{x1!r} overlaps {x2!r}"
