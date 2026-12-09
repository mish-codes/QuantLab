"""Markets, delayed data download (yfinance) and the scan pipeline."""
from __future__ import annotations

import logging
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pandas as pd

from .core import analyse, rank

logger = logging.getLogger(__name__)

# Starter universes (~40 liquid names each). Extend freely; Yahoo suffixes:
# none = US, .L = London, .NS = NSE.
MARKETS = {
    "US": {
        "tz": "America/New_York", "open": time(9, 30), "close": time(16, 0), "suffix": "",
        "tickers": """AAPL MSFT NVDA AMZN GOOGL META TSLA AVGO JPM V MA UNH XOM LLY JNJ PG HD
        COST NFLX AMD CRM ORCL BAC WMT KO PEP CSCO INTC QCOM ADBE DIS MRK ABBV CVX TMO PFE
        NKE GS MS CAT BA""".split(),
    },
    "UK": {
        "tz": "Europe/London", "open": time(8, 0), "close": time(16, 30), "suffix": ".L",
        "tickers": """AZN SHEL HSBA ULVR BP RIO GSK REL DGE LSEG BATS NG BARC LLOY VOD GLEN
        AAL BA RR TSCO PRU AV NWG IMB SSE CPG EXPN HLN LGEN STAN BT-A ABF IAG III ANTO
        AHT BNZL SGE WPP SMIN""".split(),
    },
    "India": {
        "tz": "Asia/Kolkata", "open": time(9, 15), "close": time(15, 30), "suffix": ".NS",
        "tickers": """RELIANCE TCS HDFCBANK ICICIBANK INFY SBIN BHARTIARTL ITC LT KOTAKBANK
        AXISBANK HINDUNILVR BAJFINANCE MARUTI SUNPHARMA M&M TITAN ASIANPAINT ULTRACEMCO
        NTPC POWERGRID ONGC COALINDIA WIPRO HCLTECH TECHM ADANIENT ADANIPORTS JSWSTEEL
        TATASTEEL HINDALCO BAJAJFINSV NESTLEIND DRREDDY CIPLA GRASIM HEROMOTOCO EICHERMOT
        BRITANNIA APOLLOHOSP""".split(),
    },
}


def market_open(market: str, now: datetime | None = None) -> bool:
    """Weekday + hours check (ignores exchange holidays)."""
    m = MARKETS[market]
    now = (now or datetime.now(ZoneInfo("UTC"))).astimezone(ZoneInfo(m["tz"]))
    return now.weekday() < 5 and m["open"] <= now.time() <= m["close"]


def fetch(market: str, interval: str = "15m", period: str = "30d") -> dict[str, pd.DataFrame]:
    """Delayed intraday bars per symbol. Yahoo keeps ~60 days of 15m bars.

    Never raises for Yahoo problems: a failed or rate-limited download returns
    an empty dict, and any symbol whose bars can't be read is skipped.
    """
    import yfinance as yf

    m = MARKETS[market]
    symbols = [t + m["suffix"] for t in m["tickers"]]
    try:
        raw = yf.download(
            symbols, period=period, interval=interval, group_by="ticker",
            auto_adjust=False, progress=False, threads=True,
        )
    except Exception as e:  # rate limit, network error, Yahoo response change
        logger.warning("download failed for %s: %s", market, e)
        return {}
    if raw is None or raw.empty:
        return {}
    out = {}
    for s in symbols:
        try:
            if s not in raw.columns.get_level_values(0):
                continue
            df = raw[s].dropna(how="all")
            if not isinstance(df, pd.DataFrame) or df.empty:
                continue
            df.index = df.index.tz_convert(m["tz"]) if df.index.tz else df.index.tz_localize(m["tz"])
        except Exception as e:  # one bad symbol shouldn't kill the download
            logger.warning("skip %s: %s", s, e)
            continue
        out[s.removesuffix(m["suffix"])] = df
    return out


def scan(bars: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for sym, df in bars.items():
        try:
            r = analyse(df)
        except Exception as e:  # one bad symbol shouldn't kill the board
            logger.warning("skip %s: %s", sym, e)
            continue
        if r:
            rows.append({"symbol": sym, **r})
    if not rows:
        return pd.DataFrame()
    return rank(pd.DataFrame(rows).set_index("symbol"))
