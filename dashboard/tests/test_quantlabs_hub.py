"""Frontend tests for the QuantLabs project hub (pages/0_QuantLabs.py)."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

PAGE = str(Path(__file__).resolve().parents[1] / "pages" / "0_QuantLabs.py")
LAND_REGISTRY = "landregistry.gov.uk"


@pytest.fixture(autouse=True)
def _fresh_cache():
    st.cache_data.clear()
    yield
    st.cache_data.clear()


def _run():
    # st.page_link can't resolve sibling pages when a page file is the
    # AppTest entrypoint (same reason nav.render_sidebar wraps it), so
    # stub it out.
    with patch("streamlit.page_link"):
        at = AppTest.from_file(PAGE, default_timeout=30)
        at.run()
    return at


def _recording_get(calls):
    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {}
        return resp
    return fake_get


def test_loads_without_error():
    at = _run()
    assert not at.exception, f"Page crashed: {at.exception}"


def test_has_projects_and_health_tabs():
    at = _run()
    assert [t.label for t in at.tabs][:2] == ["All projects", "System Health"]


def test_health_checks_do_not_download_large_files():
    calls = []
    with patch("requests.get", side_effect=_recording_get(calls)):
        _run()
    land = [kw for url, kw in calls if LAND_REGISTRY in url]
    assert land, "expected a Land Registry availability check"
    assert all(kw.get("stream") is True for kw in land)


def test_health_checks_are_cached_between_visits():
    calls = []
    with patch("requests.get", side_effect=_recording_get(calls)):
        _run()
        _run()
    assert sum(LAND_REGISTRY in url for url, _ in calls) == 1


def test_admin_page_is_not_named():
    at = _run()
    text = " ".join(
        [m.value for m in at.markdown] + [w.value for w in at.warning]
        + [c.value for c in at.caption] + [i.value for i in at.info]
    )
    assert "Churros" not in text
