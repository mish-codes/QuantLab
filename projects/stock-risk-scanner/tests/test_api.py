import asyncio
from datetime import datetime, UTC
from unittest.mock import patch

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from src.scanner.models import RiskMetrics, ScanRequest, ScanResult


def _fake_result(request: ScanRequest) -> ScanResult:
    return ScanResult(
        tickers=request.tickers,
        weights=request.weights,
        metrics=RiskMetrics(
            var_pct=-2.1,
            cvar_pct=-3.0,
            max_drawdown_pct=-12.5,
            volatility_pct=18.0,
            sharpe_ratio=0.9,
        ),
        narrative="Test narrative.",
        generated_at=datetime.now(UTC),
    )


@pytest.fixture(autouse=True)
def fake_scan():
    """Never hit yfinance or the Anthropic API from the API tests."""
    with patch("src.scanner.main.scan", side_effect=_fake_result) as mock_scan:
        yield mock_scan


@pytest.fixture
async def app():
    from src.scanner.db_models import Base
    from src.scanner.main import create_app

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    app = create_app()
    app.state.session_factory = factory
    yield app
    await engine.dispose()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


class TestHealthEndpoint:
    async def test_health(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class _BrokenSession:
    async def execute(self, *args, **kwargs):
        raise RuntimeError("could not connect to postgresql://scanner:s3cret@db-host/scanner")


async def _broken_session():
    yield _BrokenSession()


class TestHealthDb:
    async def test_db_connected(self, client):
        resp = await client.get("/api/health/db")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert resp.json()["database"] == "connected"

    async def test_db_error_does_not_leak_exception_text(self, app, client):
        from src.scanner.main import get_session

        app.dependency_overrides[get_session] = _broken_session
        resp = await client.get("/api/health/db")

        assert resp.status_code == 200
        assert resp.json() == {"status": "error", "database": "unavailable"}
        assert "s3cret" not in resp.text


class TestCreateScan:
    async def test_returns_pending(self, client):
        resp = await client.post(
            "/api/scan",
            json={"tickers": ["AAPL", "MSFT"], "weights": [0.6, 0.4]},
        )
        assert resp.status_code == 202
        data = resp.json()
        assert data["status"] == "pending"
        assert "id" in data

    async def test_scan_runs_off_the_event_loop(self, client, fake_scan):
        """The scan is synchronous (yfinance + Anthropic), so it must run in a
        worker thread rather than block the event loop."""
        where = []

        def recording_scan(request):
            try:
                asyncio.get_running_loop()
                where.append("event loop")
            except RuntimeError:
                where.append("worker thread")
            return _fake_result(request)

        fake_scan.side_effect = recording_scan
        resp = await client.post("/api/scan", json={"tickers": ["AAPL"], "weights": [1.0]})

        assert resp.status_code == 202
        assert where == ["worker thread"]


class TestGetScan:
    async def test_returns_completed_scan_by_id(self, client):
        resp = await client.post(
            "/api/scan",
            json={"tickers": ["AAPL"], "weights": [1.0]},
        )
        scan_id = resp.json()["id"]

        resp = await client.get(f"/api/scans/{scan_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == scan_id
        assert data["status"] == "complete"
        assert data["var_pct"] == -2.1
        assert data["narrative"] == "Test narrative."

    async def test_failed_scan_is_recorded(self, client, fake_scan):
        fake_scan.side_effect = RuntimeError("no price data")
        resp = await client.post("/api/scan", json={"tickers": ["AAPL"], "weights": [1.0]})

        data = (await client.get(f"/api/scans/{resp.json()['id']}")).json()
        assert data["status"] == "failed"
        assert data["error_message"] == "no price data"

    async def test_returns_404_for_missing_id(self, client):
        resp = await client.get("/api/scans/9999")
        assert resp.status_code == 404


class TestListScans:
    async def test_returns_list(self, client):
        resp = await client.get("/api/scans")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestCors:
    @staticmethod
    async def _preflight(client, origin: str):
        return await client.options(
            "/api/scans",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )

    async def test_dashboard_origin_allowed(self, client):
        resp = await self._preflight(client, "https://quantlabs.streamlit.app")
        assert resp.headers.get("access-control-allow-origin") == "https://quantlabs.streamlit.app"

    async def test_retired_origin_rejected(self, client):
        resp = await self._preflight(client, "https://finbytes.streamlit.app")
        assert "access-control-allow-origin" not in resp.headers


class TestStartupLogging:
    def test_db_log_fields_exclude_credentials(self):
        from src.scanner.main import db_log_fields

        fields = db_log_fields("postgresql+asyncpg://scanner:s3cret@db.example.com:5432/scanner")

        assert fields == {"db_dialect": "postgresql+asyncpg", "db_host": "db.example.com"}
        assert "s3cret" not in repr(fields)

    async def test_lifespan_logs_dialect_and_host_only(self, monkeypatch):
        from structlog.testing import capture_logs

        from src.scanner import main

        monkeypatch.setattr(main, "DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        with capture_logs() as logs:
            async with main.lifespan(main.create_app()):
                pass

        started = next(e for e in logs if e["event"] == "app_started")
        assert started["db_dialect"] == "sqlite+aiosqlite"
        assert "database" not in started
