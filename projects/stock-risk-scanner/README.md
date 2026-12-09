# Stock Risk Scanner (backend)

A FastAPI service that scores the risk of a stock portfolio. It is the backend for the
[Stock Risk Scanner](https://quantlabs.streamlit.app/Stock_Risk_Scanner) page of the QuantLab dashboard.

For a list of tickers and weights it downloads prices from Yahoo Finance (`yfinance`), computes
daily portfolio returns, and reports:

- 95% historical VaR and CVaR (daily)
- maximum drawdown
- annualised volatility
- Sharpe ratio (risk-free rate of 0)

It also writes a short plain-English summary of these metrics. When `ANTHROPIC_API_KEY` is set
this comes from Claude; otherwise the service returns a templated summary of the numbers.

Scans run as background tasks and are stored with async SQLAlchemy (Postgres in production,
SQLite locally). Code is in `src/scanner/`.

## Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/api/health/db` | Database connectivity check |
| `POST` | `/api/scan` | Start a scan; returns `202` with `{"id": ..., "status": "pending"}` |
| `GET` | `/api/scans/{scan_id}` | One scan: status (`pending`, `complete`, `failed`), metrics and narrative |
| `GET` | `/api/scans?limit=10` | Most recent scans |

Example request body for `POST /api/scan` (weights must sum to 1; `period` defaults to `1y`):

```json
{"tickers": ["AAPL", "MSFT"], "weights": [0.6, 0.4], "period": "1y"}
```

Interactive API docs are at `/docs` while the service is running.

## Run locally

Python 3.11.

```bash
cd projects/stock-risk-scanner
pip install -e ".[dev]"
uvicorn src.scanner.main:app --reload
```

With no environment variables set, the service uses a local SQLite file (`scanner.db`) and the
templated narrative. The variables in [`.env.example`](.env.example) are:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy async URL, e.g. `postgresql+asyncpg://user:pass@host/dbname` |
| `ANTHROPIC_API_KEY` | Optional; enables AI-written narratives |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Used by the Postgres container in Docker Compose |

Tables are created on startup. To manage the schema with Alembic instead, run
`alembic upgrade head`, which uses `DATABASE_URL` when it is set.

### Docker Compose

Runs the API with a Postgres 16 container:

```bash
cp .env.example .env    # then edit the values
docker compose up --build
```

The API listens on http://localhost:8000.

## Tests

```bash
pytest -v
```

The tests mock `yfinance` and the Anthropic client and use in-memory SQLite, so they need no
network access or database server. CI runs them on every push (`.github/workflows/test.yml`).

## Deployment

Deployed on Render's free tier from the `master` branch. The free web service sleeps after
15 minutes without traffic, so the first request after that can take 30 to 60 seconds. The
free Postgres database expires after 30 days; see [`docs/MAINTENANCE.md`](../../docs/MAINTENANCE.md)
for how it is recreated.
