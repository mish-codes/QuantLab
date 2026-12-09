# QuantLab

[![Tests](https://github.com/mish-codes/QuantLab/actions/workflows/test.yml/badge.svg?branch=master)](https://github.com/mish-codes/QuantLab/actions/workflows/test.yml)

Around 30 Streamlit apps covering risk, portfolio and market analytics, plus the backend service and cloud exercises that sit behind some of them.

**Live: [quantlabs.streamlit.app/QuantLabs](https://quantlabs.streamlit.app/QuantLabs)**. The first load can take around 30 seconds while the app wakes up. The root URL opens on my CV; the link above goes straight to the app hub.

Companion blog: [FinBytes](https://mish-codes.github.io/FinBytes/), with longer write-ups on Python internals, design and finance.

## Featured apps

| App | What it does |
|---|---|
| [Stock Risk Scanner](https://quantlabs.streamlit.app/Stock_Risk_Scanner) | Portfolio risk scan served by a FastAPI + Postgres backend on Render, with optional AI-written narratives |
| [VaR & CVaR](https://quantlabs.streamlit.app/VaR_CVaR) | Historical and parametric Value at Risk and Conditional VaR |
| [Portfolio Optimization](https://quantlabs.streamlit.app/Portfolio_Optimization) | Efficient frontier, max-Sharpe and min-volatility portfolios |
| [Algo Trading Backtest](https://quantlabs.streamlit.app/Algo_Trading) | SMA-crossover and momentum strategies with equity curves |
| [Time Series](https://quantlabs.streamlit.app/Time_Series) | Trend, seasonal and residual decomposition with ACF |
| [Order-Block Detection](https://quantlabs.streamlit.app/Order_Blocks) | Swing structure, order blocks and a liquidity score on delayed intraday bars |
| [Global Risk Contagion](https://quantlabs.streamlit.app/Global_Contagion) | Geopolitical shocks replayed on a 3D globe as bond-yield contagion |
| [London House Prices](https://quantlabs.streamlit.app/London_House_Prices) | Ten years of Land Registry data: postcode growth, comparison and brand effect |

All apps, grouped as they are on the hub:

| Category | Apps |
|---|---|
| Quantitative finance & markets | 10 |
| Personal finance & property | 9 |
| Data science & analytics | 4 |
| Tech demos & references | 3 |
| Geopolitics & risk | 1 |
| Experiments (unfinished, collapsed on the hub) | 5 |

## How it's built

- **App.** A Streamlit multipage app in `dashboard/`. One registry, `dashboard/lib/projects.py`, drives the hub, so adding an app is one entry there plus a page. Shared UI and the maths behind the pages live in small modules under `dashboard/lib/`, so pages stay thin and the logic is unit-testable.
- **Data.** The larger datasets (Land Registry prices, contagion events, benchmark rates) are committed as parquet and rebuilt by the ETL scripts in `scripts/` and `dashboard/scripts/`, so those pages don't depend on a live API.
- **Backend.** [`projects/stock-risk-scanner/`](projects/stock-risk-scanner/) is a FastAPI service with async SQLAlchemy, Alembic, Postgres and Docker, deployed on Render.
- **Tests and CI.** About 500 dashboard tests (unit tests on `lib/` plus Streamlit `AppTest` page tests) and the backend's pytest suite run in GitHub Actions on every push. The results are published back into the app, where most pages have a Tests tab listing their own tests.
- **Cloud.** Exercises 09–20 pair fixed-income maths with AWS where it fits: S3 ingestion, RDS, Lambda behind API Gateway, a GitHub Actions deploy through OIDC (no stored AWS keys), SQS/SNS alerts, and Terraform for newer infrastructure.

## Exercises

Each exercise is self-contained, with its own `pyproject.toml`. All except 07 (Docker packaging only) have a pytest suite.

| # | Topic | What it builds |
|---|---|---|
| 01 | [pytest & TDD](exercises/01-pytest-tdd/) | Fixtures, parametrize, approx, the TDD cycle |
| 02 | [Pydantic](exercises/02-pydantic/) | Validators, computed fields, serialisation |
| 03 | [FastAPI](exercises/03-fastapi/) | Routes, status codes, TestClient |
| 04 | [Async Python](exercises/04-async/) | async/await, gather, aiohttp |
| 05 | [yfinance](exercises/05-yfinance/) | Market data, pandas, data quality |
| 06 | [Claude API](exercises/06-claude-api/) | Anthropic SDK, prompts, error handling |
| 07 | [Docker](exercises/07-docker/) | Dockerfile, compose, multi-stage builds |
| 08 | [PostgreSQL](exercises/08-postgres-sqlalchemy/) | SQLAlchemy 2.0 async models and queries, Postgres via Docker Compose |
| 09 | [Treasury par-yield data layer](exercises/09-aws-fundamentals/) | US Treasury par yields from FRED, with curve-shape classification |
| 10 | [S3 ingestion](exercises/10-s3-data-ingestion/) | Treasury par-yield pipeline into S3 |
| 11 | [RDS PostgreSQL](exercises/11-rds-postgresql/) | Alembic migrations on RDS |
| 12 | [Lambda + API Gateway](exercises/12-lambda-api-gateway/) | Spot-curve bootstrapping from par yields |
| 13 | [CI/CD with GitHub Actions](exercises/13-cicd-github-actions/) | Forward-rate curve, deployed through OIDC |
| 14 | [Terraform](exercises/14-terraform-curve-fitting/) | Nelson-Siegel and Svensson curve fitting |
| 15 | [SQS / SNS](exercises/15-sqs-sns-credit-spreads/) | Credit spreads and CDS default-probability bootstrapping |
| 16 | [WebSockets](exercises/16-websockets-realtime/) | Real-time message handler |
| 17 | [ElastiCache Redis](exercises/17-elasticache-redis/) | Cache layer for bond pricing |
| 18 | [CDS default-probability term structure](exercises/18-terraform-advanced/) | Piecewise hazard rates, survival curves and expected loss from CDS spreads |
| 19 | [OAS and Z-spread](exercises/19-cloudwatch-oas/) | Option-adjusted spread on a binomial rate tree, plus Z-spread |
| 20 | [Portfolio credit VaR by Monte Carlo](exercises/20-integration-testing-var/) | Correlated spread shocks (Cholesky) and spread duration |

## Repo layout

```
dashboard/                    Streamlit app: pages/, lib/, tests/, data/
projects/stock-risk-scanner/  FastAPI backend (Render)
exercises/                    01–20, self-contained
scripts/                      data ETL
docs/                         setup notes: AWS, OIDC, RDS, maintenance
```

## Run locally

Python 3.11.

```bash
cd dashboard
pip install -r requirements.txt
streamlit run app.py      # opens on the CV; the hub is at /QuantLabs
pytest tests/ -q          # same command CI runs
```

Backend:

```bash
cd projects/stock-risk-scanner
pip install -e ".[dev]"
pytest -v
```
