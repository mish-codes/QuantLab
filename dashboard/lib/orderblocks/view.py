"""View builders for the Order-Block page: ranked cards, chart header, stat strip.

Everything returns plain HTML strings for ``st.html``. Styles are inline
only: Streamlit's sanitizer drops class attributes, and the site-wide
``* { font-family: ... !important }`` rule means monospace needs its own
``!important``.
"""
from __future__ import annotations

import html
import math

import pandas as pd
import plotly.graph_objects as go

GREEN = "#14a028"
RED = "#c81e1e"
AMBER = "#d97706"
SLATE = "#475569"

MONO = "font-family:'JetBrains Mono',Menlo,Consolas,monospace !important"
_INK = "#0f172a"
_MUTED = "#64748b"
_FAINT = "#94a3b8"
_TRACK = "#eef0f3"
_BORDER = "#e5e7eb"

_SIDES = {
    "bull": ("Bullish", "↗", GREEN, "rgba(20,160,40,0.07)"),
    "bear": ("Bearish", "↘", RED, "rgba(200,30,30,0.07)"),
}


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _fmt(v, spec: str) -> str:
    return "–" if _missing(v) else format(v, spec)


def _move(pct) -> tuple[str, str]:
    """Formatted 2h move and its colour (by sign)."""
    if _missing(pct):
        return "–", _MUTED
    return f"{pct:+.2f}%", GREEN if pct >= 0 else RED


def _side_rows(view: pd.DataFrame, side: str) -> pd.DataFrame:
    return view[view["structure"] == side].sort_values("score", ascending=False)


def cards_html(view: pd.DataFrame, side: str, min_score: int, limit: int = 10) -> str:
    """Ranked card column for one side ('bull' or 'bear')."""
    name, arrow, colour, tint = _SIDES[side]
    rows = _side_rows(view, side)
    out = [
        f'<div style="font-weight:600;font-size:15px;color:{colour};margin:0 0 10px 0">'
        f"{arrow} {name} ({len(rows)})</div>"
    ]
    if rows.empty:
        out.append(
            f'<div style="color:{_MUTED};font-size:14px;padding:6px 0 12px 0">'
            f"No {name.lower()} names at score ≥ {min_score}</div>"
        )
        return "".join(out)

    for i, (sym, r) in enumerate(rows.head(limit).iterrows(), start=1):
        top = i == 1
        border = colour if top else _BORDER
        bg = tint if top else "#ffffff"
        score = max(0.0, min(100.0, float(r["score"])))
        move, move_colour = _move(r["roc_pct"])
        out.append(
            '<div style="display:flex;align-items:center;gap:10px;margin:0 0 6px 0">'
            f'<div style="width:22px;font-size:12px;color:{_FAINT};{MONO}">{i:02d}</div>'
            f'<div style="flex:1;border:1px solid {border};background:{bg};'
            'border-radius:8px;padding:8px 12px">'
            '<div style="display:flex;justify-content:space-between;align-items:baseline">'
            f'<span style="font-weight:700;font-size:14px;color:{_INK}">{html.escape(str(sym))}</span>'
            f'<span style="font-size:12px;color:{_MUTED};{MONO}">score '
            f'<b style="color:{_INK}">{score:.0f}</b></span></div>'
            '<div style="display:flex;align-items:center;gap:10px;margin-top:5px">'
            f'<span style="font-size:12px;color:{move_colour};white-space:nowrap;{MONO}">'
            f'{move} <span style="color:{_FAINT}">2h</span></span>'
            f'<div style="flex:1;height:4px;background:{_TRACK};border-radius:2px">'
            f'<div style="width:{score:.0f}%;height:4px;background:{colour};border-radius:2px">'
            "</div></div></div></div></div>"
        )
    if len(rows) > limit:
        out.append(
            f'<div style="color:{_FAINT};font-size:12px;margin:4px 0 0 32px">'
            f"Top {limit} of {len(rows)} shown. The rest are under All numbers.</div>"
        )
    return "".join(out)


def rank_label(view: pd.DataFrame, sym: str) -> str:
    """'#n Bullish' / '#n Bearish' by score within its side, else 'Unranked'."""
    if sym not in view.index or view.loc[sym, "structure"] not in _SIDES:
        return "Unranked"
    side = view.loc[sym, "structure"]
    pos = list(_side_rows(view, side).index).index(sym) + 1
    return f"#{pos} {_SIDES[side][0]}"


def _badge_colours(label: str) -> tuple[str, str]:
    for name, _, colour, tint in _SIDES.values():
        if name in label:
            return colour, tint
    return SLATE, "#f1f5f9"


def chart_header_html(sym: str, row: pd.Series, label: str) -> str:
    """Symbol, price, 2h move and a rank badge above the chart."""
    move, move_colour = _move(row["roc_pct"])
    colour, tint = _badge_colours(label)
    return (
        '<div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:6px 0 0 0">'
        f'<span style="font-size:22px;font-weight:700;color:{_INK}">{html.escape(str(sym))}</span>'
        f'<span style="font-size:16px;color:#334155;{MONO}">{_fmt(row["price"], ",.2f")}</span>'
        f'<span style="font-size:16px;color:{move_colour};{MONO}">{move} '
        f'<span style="font-size:12px;color:{_FAINT}">2h</span></span>'
        f'<span style="margin-left:auto;font-size:12px;font-weight:600;padding:3px 10px;'
        f'border-radius:999px;background:{tint};color:{colour}">{html.escape(label)}</span>'
        "</div>"
    )


def stat_strip_html(row: pd.Series) -> str:
    """One row of small labelled numbers under the chart."""
    status = row["ob_status"]
    cells = [
        ("Score", _fmt(row["score"], ".0f")),
        ("Rel. volume", "–" if _missing(row["relvol"]) else f"{row['relvol']:.2f}x"),
        ("ADX", _fmt(row["adx"], ".0f")),
        ("OB status", "–" if _missing(status) or status == "" else html.escape(str(status))),
        ("Distance (ATR)", _fmt(row["dist_atr"], ".2f")),
        ("Live OBs", "–" if _missing(row["live_obs"]) else f"{int(row['live_obs'])}"),
    ]
    parts = [
        '<div style="flex:1;min-width:110px;padding:10px 14px;border-right:1px solid #f1f3f5">'
        f'<div style="font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:{_FAINT}">'
        f"{label}</div>"
        f'<div style="font-size:15px;color:{_INK};margin-top:2px;{MONO}">{value}</div></div>'
        for label, value in cells
    ]
    return (
        f'<div style="display:flex;flex-wrap:wrap;border:1px solid {_BORDER};border-radius:8px;'
        f'margin:4px 0 8px 0">{"".join(parts)}</div>'
    )


# ------------------------------------------------------------------ chart
_GRID = "#f1f3f5"
_CHART_FONT = "JetBrains Mono, Menlo, Consolas, monospace"
_RIGHT_PAD = 6  # empty category slots after the last candle, for the price line
_LABEL_BG = "rgba(255,255,255,0.85)"  # so candles running behind a label don't cut it up
_HEIGHT, _MARGIN_T, _MARGIN_B = 480, 10, 30
_PLOT_PX = _HEIGHT - _MARGIN_T - _MARGIN_B  # plot-area height in pixels
_LABEL_PX = 17  # one 11px label with its backing


def _rgba(hex_colour: str, alpha: float) -> str:
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"


def level_chart(df: pd.DataFrame, row: pd.Series, levels: dict[str, float | None]) -> go.Figure:
    """Candles with the board row's order block and labelled key levels.

    ``df`` is the charted window (last ~5 sessions); ``row`` the symbol's
    board row; ``levels`` from ``levels.key_levels``. Levels that are None,
    and an order block with no live zone, are simply not drawn.
    """
    side_colour = RED if row.get("structure") == "bear" else GREEN
    labels = df.index.strftime("%d %b %H:%M").tolist()
    n = len(labels)
    close = float(df["Close"].iloc[-1])

    fig = go.Figure(go.Candlestick(
        x=labels, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
        increasing_line_color=GREEN, increasing_fillcolor=GREEN,
        decreasing_line_color=RED, decreasing_fillcolor=RED,
        name=str(row.name), showlegend=False,
    ))

    span_vals = [float(df["Low"].min()), float(df["High"].max())]
    left_labels: list[tuple[float, str, str]] = []  # (y, text, colour), stacked below

    # Order-block band: the zone the board row was scored against.
    ob_top, ob_bottom = row.get("ob_top"), row.get("ob_bottom")
    if not (_missing(ob_top) or _missing(ob_bottom)):
        fig.add_shape(type="rect", xref="paper", x0=0, x1=1, y0=ob_bottom, y1=ob_top,
                      fillcolor=_rgba(side_colour, 0.15), line_width=0, layer="below")
        left_labels.append((float(ob_top), f"Order block {ob_bottom:,.2f}–{ob_top:,.2f}",
                            side_colour))
        span_vals += [float(ob_bottom), float(ob_top)]

    # Key levels: dashed lines across the chart.
    styles = {"resistance": ("Resistance", SLATE), "support": ("Support", SLATE),
              "liquidity": ("Liquidity", AMBER)}
    for key, value in levels.items():
        if key not in styles or _missing(value):
            continue
        name, colour = styles[key]
        fig.add_shape(type="line", xref="paper", x0=0, x1=1, y0=value, y1=value,
                      line=dict(color=colour, width=1.2, dash="dash"), layer="below")
        left_labels.append((float(value), f"{name} {value:,.2f}", colour))
        span_vals.append(float(value))

    lo, hi = min(span_vals), max(span_vals)
    pad = (hi - lo) * 0.05 or abs(close) * 0.01 or 1.0
    y0, y1 = lo - pad, hi + pad

    # Labels sit at the left, just above their line. Levels close together
    # would overlap, so stack them: each label is nudged up (in pixels) until
    # it clears the one below. The price label lives on the right, alone.
    ppu = _PLOT_PX / (y1 - y0)
    prev_top = -math.inf
    for y, text, colour in sorted(left_labels, key=lambda t: t[0]):
        base = (y - y0) * ppu
        bottom = max(base, prev_top)
        prev_top = bottom + _LABEL_PX
        fig.add_annotation(xref="paper", x=0.005, xanchor="left", y=y, yanchor="bottom",
                           yshift=bottom - base, showarrow=False, bgcolor=_LABEL_BG, text=text,
                           font=dict(family=_CHART_FONT, size=11, color=colour))

    # Current price: dot on the last candle, dotted line out to the right edge.
    fig.add_trace(go.Scatter(x=[labels[-1]], y=[close], mode="markers", showlegend=False,
                             hoverinfo="skip",
                             marker=dict(size=9, color=side_colour,
                                         line=dict(color="#ffffff", width=2))))
    fig.add_shape(type="line", xref="x", x0=n - 1, x1=n - 1 + _RIGHT_PAD, y0=close, y1=close,
                  line=dict(color=side_colour, width=1, dash="dot"))
    fig.add_annotation(xref="paper", x=1, xanchor="right", y=close, yanchor="bottom",
                       showarrow=False, bgcolor=_LABEL_BG, text=f"{close:,.2f}",
                       font=dict(family=_CHART_FONT, size=11, color=side_colour))

    fig.update_layout(
        height=_HEIGHT, margin=dict(l=10, r=10, t=_MARGIN_T, b=_MARGIN_B), showlegend=False,
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", xaxis_rangeslider_visible=False,
    )
    # String labels on a category axis hide overnight/weekend gaps.
    fig.update_xaxes(type="category", range=[-0.5, n - 0.5 + _RIGHT_PAD], nticks=8,
                     gridcolor=_GRID, showline=False)
    fig.update_yaxes(range=[y0, y1], side="right", gridcolor=_GRID,
                     zeroline=False, tickfont=dict(family=_CHART_FONT, size=11))
    return fig
