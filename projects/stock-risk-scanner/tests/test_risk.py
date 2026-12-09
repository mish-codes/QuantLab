import pytest
import numpy as np
import pandas as pd


class TestPortfolioReturns:
    """Asset returns aggregate across a portfolio as SIMPLE returns:
    R_p = sum(w_i * R_i). A weighted sum of log returns is not the
    portfolio's log return."""

    def test_weighted_sum_of_simple_returns(self):
        from src.scanner.risk import portfolio_log_returns

        # Day 1: A +20%, B -5%. Day 2: A -10%, B +10%.
        prices = pd.DataFrame({"A": [100.0, 120.0, 108.0], "B": [100.0, 95.0, 104.5]})
        weights = [0.75, 0.25]

        # Hand-computed portfolio simple returns:
        #   day 1: 0.75 * 0.20 + 0.25 * (-0.05) = 0.1375
        #   day 2: 0.75 * (-0.10) + 0.25 * 0.10 = -0.05
        expected = np.log1p([0.1375, -0.05])

        np.testing.assert_allclose(
            portfolio_log_returns(prices, weights), expected, rtol=1e-12
        )

    def test_offsetting_assets_give_flat_portfolio(self):
        from src.scanner.risk import calculate_risk_metrics

        # A: +10% then -10%; B: -10% then +10%. A 50/50 portfolio earns
        # exactly 0% each day, so it has no loss, drawdown or volatility.
        # (Weighting log returns instead would show a -0.5% loss each day.)
        prices = pd.DataFrame({"A": [100.0, 110.0, 99.0], "B": [100.0, 90.0, 99.0]})
        metrics = calculate_risk_metrics(prices, weights=[0.5, 0.5])

        assert metrics.var_pct == pytest.approx(0.0, abs=1e-9)
        assert metrics.cvar_pct == pytest.approx(0.0, abs=1e-9)
        assert metrics.max_drawdown_pct == pytest.approx(0.0, abs=1e-9)
        assert metrics.volatility_pct == pytest.approx(0.0, abs=1e-9)


class TestCalculateRiskMetrics:
    def test_var_and_cvar(self):
        from src.scanner.risk import calculate_risk_metrics

        # Create a predictable declining asset
        prices = pd.DataFrame({"A": np.linspace(100, 80, 252)})
        metrics = calculate_risk_metrics(prices, weights=[1.0])
        # Steadily declining: VaR should be negative
        assert metrics.var_pct < 0
        # CVaR should be worse (more negative) than VaR
        assert metrics.cvar_pct <= metrics.var_pct

    def test_max_drawdown(self):
        from src.scanner.risk import calculate_risk_metrics

        # Price goes 100 -> 120 -> 90 -> 110
        prices = pd.DataFrame({"A": [100.0, 110.0, 120.0, 90.0, 100.0, 110.0]})
        metrics = calculate_risk_metrics(prices, weights=[1.0])
        # Max drawdown: peak 120 to trough 90 = -25%
        assert metrics.max_drawdown_pct == pytest.approx(-25.0, abs=1.0)

    def test_sharpe_ratio_sign(self):
        from src.scanner.risk import calculate_risk_metrics

        # Upward trending asset should have positive Sharpe
        prices = pd.DataFrame({"A": np.linspace(100, 130, 252)})
        metrics = calculate_risk_metrics(prices, weights=[1.0])
        assert metrics.sharpe_ratio > 0

        # Downward trending asset should have negative Sharpe
        prices_down = pd.DataFrame({"A": np.linspace(100, 70, 252)})
        metrics_down = calculate_risk_metrics(prices_down, weights=[1.0])
        assert metrics_down.sharpe_ratio < 0
