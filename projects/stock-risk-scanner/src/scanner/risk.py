import numpy as np
import pandas as pd
from src.scanner.models import RiskMetrics


def portfolio_log_returns(prices: pd.DataFrame, weights: list[float]) -> np.ndarray:
    """Daily portfolio log returns, with weights held constant each day.

    Simple returns aggregate across assets (R_p = sum w_i * R_i); log
    returns do not. So weight the per-asset simple returns first, then
    convert the portfolio return to a log return, which sums over time.
    """
    simple_returns = prices.pct_change().dropna()
    portfolio_simple = simple_returns.to_numpy() @ np.asarray(weights, dtype=float)
    return np.log1p(portfolio_simple)


def calculate_risk_metrics(prices: pd.DataFrame, weights: list[float]) -> RiskMetrics:
    portfolio_returns = portfolio_log_returns(prices, weights)

    # VaR (95%) — 5th percentile
    var = float(np.percentile(portfolio_returns, 5))

    # CVaR — mean of returns worse than VaR
    cvar = float(portfolio_returns[portfolio_returns <= var].mean())

    # Max drawdown from cumulative returns (use exp(cumsum) for log returns)
    cumulative = np.exp(np.cumsum(portfolio_returns))
    running_max = np.maximum.accumulate(cumulative)
    drawdowns = (cumulative - running_max) / running_max
    max_dd = float(drawdowns.min())

    # Annualized volatility
    vol = float(portfolio_returns.std() * np.sqrt(252))

    # Sharpe ratio (risk-free rate = 0)
    annual_return = float(portfolio_returns.mean() * 252)
    sharpe = annual_return / vol if vol > 0 else 0.0

    return RiskMetrics(
        var_pct=round(var * 100, 2),
        cvar_pct=round(cvar * 100, 2),
        max_drawdown_pct=round(max_dd * 100, 2),
        volatility_pct=round(vol * 100, 2),
        sharpe_ratio=round(sharpe, 2),
    )
