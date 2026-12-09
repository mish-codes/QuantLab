"""Order-block detection & liquidity scoring — an educational method demo on delayed intraday bars."""

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import streamlit as st
from orderblocks.data import MARKETS, fetch, market_open, scan
from orderblocks.levels import key_levels
from orderblocks.view import cards_html, chart_header_html, level_chart, rank_label, stat_strip_html
from page_init import setup_page
from tech_footer import render_tech_footer
from test_tab import render_test_tab

TITLE = "Order-block detection & liquidity scoring"
LEVEL_BARS = 26 * 5  # ~last 5 sessions of 15-minute bars: where the chart levels come from
CHART_SESSIONS = 2   # sessions drawn; fewer than the level window so a big earlier move can't squash the chart


class NoDataError(Exception):
    """Yahoo returned nothing usable (rate limit, outage, or every symbol failed)."""


@st.cache_data(ttl=15 * 60, show_spinner="Downloading delayed bars…")
def load(market: str):
    bars = fetch(market)
    if not bars:
        # Raising (rather than returning empty) keeps a failed download out of
        # the 15-minute cache, so the next visit retries Yahoo.
        raise NoDataError(market)
    return bars, scan(bars), datetime.now(ZoneInfo("Europe/London"))


def render_board(market: str, min_score: int, only_near: bool) -> None:
    try:
        bars, board, fetched = load(market)
    except NoDataError:
        st.warning(
            f"Yahoo Finance didn't return any {market} data just now — it may be "
            "rate-limiting this server. Please try again in a few minutes."
        )
        return

    status = "open" if market_open(market) else "closed"
    st.caption(
        f"{market} market {status} · fetched {fetched:%H:%M} UK · 15-min bars · "
        "data delayed (Yahoo), personal use only · not investment advice"
    )

    if board.empty:
        st.warning(
            f"Yahoo returned {market} bars, but none had enough history to analyse "
            "(each symbol needs at least 100 bars)."
        )
        return

    view = board[board["score"] >= min_score]
    if only_near:
        view = view[view["near_ob"]]

    # ---- ranked board
    left, right = st.columns(2, gap="large")
    for col, side in ((left, "bull"), (right, "bear")):
        with col:
            st.html(cards_html(view, side, min_score))

    cols = ["score", "price", "roc_pct", "relvol", "adx", "ob_status", "dist_atr", "ob_bottom", "ob_top"]
    fmt = {"price": "{:.2f}", "roc_pct": "{:+.2f}%", "relvol": "{:.2f}x", "adx": "{:.0f}",
           "dist_atr": "{:.2f}", "ob_bottom": "{:.2f}", "ob_top": "{:.2f}", "score": "{:.0f}"}
    with st.expander("All numbers"):
        for side, title in (("bull", "Bullish"), ("bear", "Bearish")):
            t = view[view["structure"] == side][cols]
            st.markdown(f"**{title} ({len(t)})**")
            st.dataframe(t.style.format(fmt, na_rep="–"), width="stretch")

    # ---- chart
    sym = st.selectbox("Chart", board.index.tolist())
    row = board.loc[sym]
    full = bars[sym].dropna(subset=["Close"])
    levels = key_levels(full.iloc[-LEVEL_BARS:], row["structure"])
    sessions = full.index.normalize().unique()
    shown = full[full.index.normalize() >= sessions[-CHART_SESSIONS]]
    st.html(chart_header_html(sym, row, rank_label(view, sym)))
    st.plotly_chart(level_chart(shown, row, levels), width="stretch")
    st.html(stat_strip_html(row))


tab_app, tab_tests = setup_page(
    TITLE,
    "Swing structure, order blocks and a liquidity score on delayed 15-minute bars — US, UK and India large caps",
)

with tab_app:
    with st.expander("Methodology"):
        st.markdown("""
        Order blocks and swing structure come from the "Smart Money Concepts" (ICT) trading literature; this page implements its own scoring.

        - **Swing detection:** a swing high (low) is a bar whose high (low) is the extreme of the 3 bars either side. It is only confirmed 3 bars later, so there is no look-ahead.
        - **Break of structure:** a close above the latest unbroken swing high is a bullish break; a close below the latest swing low is a bearish break. The most recent break sets the stock's structure.
        - **Order block (OB):** the last opposite candle before the move that broke structure — for a bullish break, the last bearish candle at or before the move's lowest low (mirrored for bearish).
        - **Fresh / tested / broken:** an OB is *fresh* until price trades back into it (*tested*), and *broken* once a later close goes through its far side.
        - **Score (0–100, ranked within each market):** 40% relative volume (today's volume so far vs the same time of day on previous sessions), 30% momentum aligned with the structure, 30% ADX trend strength. The score is zeroed when ADX < 20 (choppy), when momentum runs against the structure, or when there is no structure yet.
        - **Chart levels:** Resistance is the nearest confirmed swing high above the last price and Support the nearest swing low below it, both from the last ~5 sessions (the chart itself shows the last 2). Liquidity is the next swing low below support (next swing high above resistance for a bearish structure), where resting stops tend to cluster. They are drawn on the chart only and are not part of the score.
        """)

    c1, c2, c3, c4 = st.columns([1.2, 1.5, 1.6, 0.8])
    market = c1.radio("Market", list(MARKETS), horizontal=True)
    min_score = c2.slider("Min score", 0, 100, 50)
    only_near = c3.checkbox("Only price within 1 ATR of its order block", False)
    if c4.button("Refresh now"):
        load.clear()

    st.divider()
    render_board(market, min_score, only_near)

with tab_tests:
    render_test_tab("test_order_blocks.py")

# -- Tech stack ---------------------------------------------------------------
render_tech_footer(["Python", "pandas", "NumPy", "yfinance", "Plotly", "Streamlit"])
