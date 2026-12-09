"""Tests for the Order-block detection & liquidity scoring page and its data layer.

yfinance is always mocked: either with synthetic 15-minute bars shaped like
``yf.download(..., group_by="ticker")`` output, or with failures (rate limit,
empty response) to check the page degrades to a friendly warning.
"""
import logging
import re
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from lib.orderblocks.data import MARKETS, fetch, scan

# Absolute path: newer Streamlit resolves relative AppTest paths against the
# calling test file rather than the cwd, so "pages/..." alone breaks there.
PAGE = str(Path(__file__).resolve().parents[1] / "pages" / "44_Order_Blocks.py")
TITLE = "Order-block detection & liquidity scoring"


def _intraday_bars(symbols, sessions=30, seed=7):
    """MultiIndex (ticker, field) frame of 15-minute bars, ~26 bars/session."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(end="2026-12-08", periods=sessions)
    idx = pd.DatetimeIndex(
        [d + pd.Timedelta(hours=9, minutes=30 + 15 * i) for d in days for i in range(26)]
    ).tz_localize("America/New_York")
    n = len(idx)
    frames = {}
    for k, s in enumerate(symbols):
        drift = 0.05 if k % 2 == 0 else -0.05
        close = 100 + np.cumsum(rng.normal(drift, 0.5, n))
        open_ = close + rng.normal(0, 0.3, n)
        frames[s] = pd.DataFrame(
            {
                "Open": open_,
                "High": np.maximum(open_, close) + rng.random(n) * 0.4,
                "Low": np.minimum(open_, close) - rng.random(n) * 0.4,
                "Close": close,
                "Adj Close": close,
                "Volume": rng.integers(10_000, 100_000, n),
            },
            index=idx,
        )
    return pd.concat(frames, axis=1)


def _fake_download(tickers, **kwargs):
    return _intraday_bars(list(tickers)[:6])


@pytest.fixture(autouse=True)
def _fresh_cache():
    st.cache_data.clear()
    yield
    st.cache_data.clear()


@pytest.fixture
def intraday_download():
    with patch("yfinance.download", side_effect=_fake_download):
        yield


def _run():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    return at


def _visible(html: str) -> str:
    """Text a visitor sees in an st.html block: no <style> rules, no tags."""
    html = re.sub(r"(?is)<style.*?</style>", " ", html)
    return re.sub(r"<[^>]+>", " ", html)


def _page_text(at) -> str:
    """Visible text of the App tab. The Tests tab is left out on purpose: it
    lists test names (e.g. test_no_setups_or_signals_wording), which aren't
    the app's own wording."""
    app = at.tabs[0]
    parts = [m.value for m in app.markdown] + [c.value for c in app.caption]
    parts += [s.value for s in app.subheader] + [w.value for w in app.warning]
    parts += [e.label for e in app.expander]
    parts += [_visible(h.value) for h in app.get("html")]
    return " ".join(parts)


class TestOrderBlocksPage:
    def test_loads_without_error(self, intraday_download):
        at = _run()
        assert not at.exception, f"Page crashed: {at.exception}"

    def test_shows_title(self, intraday_download):
        at = _run()
        assert TITLE in " ".join(m.value for m in at.markdown)

    def test_has_top_level_tabs(self, intraday_download):
        at = _run()
        assert len(at.tabs) >= 2

    def test_methodology_expander(self, intraday_download):
        at = _run()
        assert "Methodology" in [e.label for e in at.expander]
        text = " ".join(m.value for m in at.markdown)
        for phrase in ("Swing detection", "Break of structure", "Order block",
                       "Fresh / tested / broken", "40% relative volume", "ADX < 20",
                       "Chart levels", "not part of the score",
                       "Smart Money Concepts", "its own scoring"):
            assert phrase in text, phrase

    def test_market_choices(self, intraday_download):
        at = _run()
        assert list(at.radio[0].options) == ["US", "UK", "India"]

    def test_caption_keeps_disclaimer(self, intraday_download):
        at = _run()
        captions = " ".join(c.value for c in at.caption)
        assert "delayed" in captions and "not investment advice" in captions

    def test_renders_bull_and_bear_boards(self, intraday_download):
        at = _run()
        html = " ".join(h.value for h in at.html)
        assert "Bullish (" in html and "Bearish (" in html
        assert "2h" in html, "expected at least one ranked card"
        assert "All numbers" in [e.label for e in at.expander]

    def test_all_numbers_keeps_the_tables(self, intraday_download):
        at = _run()
        assert len(at.dataframe) >= 2

    def test_chart_shows_last_two_sessions(self, intraday_download):
        """A big move earlier in the week mustn't squash the levels: the chart
        covers two sessions (levels still come from five)."""
        import json
        at = _run()
        fig = json.loads(at.get("plotly_chart")[0].proto.spec)
        days = {label[:6] for label in fig["data"][0]["x"]}
        assert len(days) == 2, sorted(days)

    def test_chart_renders(self, intraday_download):
        at = _run()
        assert len(at.get("plotly_chart")) >= 1
        html = " ".join(h.value for h in at.html)
        assert "Rel. volume" in html, "expected the stat strip under the chart"

    def test_no_setups_or_signals_wording(self, intraday_download):
        at = _run()
        text = _page_text(at).lower()
        assert "not investment advice" in text, "App-tab text came back empty"
        for word in ("setup", "signal", "best trade", "entry", "exit"):
            assert word not in text, word

    @pytest.mark.parametrize("market", ["UK", "India"])
    def test_switch_market(self, intraday_download, market):
        at = _run()
        at.radio[0].set_value(market).run()
        assert not at.exception, f"Page crashed on {market}: {at.exception}"
        assert f"{market} market" in " ".join(c.value for c in at.caption)

    def test_rate_limit_shows_warning(self):
        with patch("yfinance.download", side_effect=Exception("Too Many Requests. Rate limited.")):
            at = _run()
        assert not at.exception
        assert any("rate-limiting" in w.value for w in at.warning)

    def test_empty_download_shows_warning(self, mock_empty_data):
        at = _run()
        assert not at.exception
        assert len(at.warning) >= 1

    def test_failed_download_is_not_cached(self):
        with patch("yfinance.download", side_effect=Exception("429")):
            first = _run()
        assert any("rate-limiting" in w.value for w in first.warning)
        with patch("yfinance.download", side_effect=_fake_download):
            second = _run()
        assert not second.warning
        assert len(second.dataframe) >= 2


class TestFetch:
    def test_skips_symbols_that_fail(self):
        def partly_broken(tickers, **kwargs):
            raw = _intraday_bars(list(tickers)[:4])
            raw[list(tickers)[3]] = np.nan  # fourth symbol came back empty
            return raw

        with patch("yfinance.download", side_effect=partly_broken):
            bars = fetch("US")
        assert sorted(bars) == sorted(MARKETS["US"]["tickers"][:3])

    def test_download_error_returns_empty(self):
        with patch("yfinance.download", side_effect=Exception("Too Many Requests")):
            assert fetch("UK") == {}

    def test_bars_use_market_timezone_and_drop_suffix(self):
        with patch("yfinance.download", side_effect=_fake_download):
            bars = fetch("UK")
        assert bars, "expected some bars"
        sym, df = next(iter(bars.items()))
        assert not sym.endswith(".L")
        assert str(df.index.tz) == "Europe/London"


class TestScan:
    def test_scores_bounded_and_sorted(self):
        with patch("yfinance.download", side_effect=_fake_download):
            board = scan(fetch("US"))
        assert not board.empty
        assert board["score"].between(0, 100).all()
        assert board["score"].is_monotonic_decreasing


class TestLogging:
    """Data-layer problems go to the module logger, not stdout."""

    def test_failed_download_is_logged(self, caplog, capsys):
        with caplog.at_level(logging.WARNING):
            with patch("yfinance.download", side_effect=Exception("Too Many Requests")):
                fetch("UK")
        assert "download failed for UK" in caplog.text
        assert capsys.readouterr().out == ""

    def test_symbol_that_fails_analysis_is_logged(self, caplog, capsys):
        bars = {"AAPL": _intraday_bars(["AAPL"])["AAPL"]}
        with caplog.at_level(logging.WARNING):
            with patch("lib.orderblocks.data.analyse", side_effect=ValueError("boom")):
                board = scan(bars)
        assert board.empty
        assert "skip AAPL: boom" in caplog.text
        assert capsys.readouterr().out == ""
