"""CI badge data (lib/ci_status.py): latest Tests-workflow run on master."""
from unittest.mock import MagicMock, patch

import pytest

from lib.ci_status import fetch_ci_status


@pytest.fixture(autouse=True)
def _fresh_cache():
    fetch_ci_status.clear()
    yield
    fetch_ci_status.clear()


def _response(runs):
    resp = MagicMock()
    resp.json.return_value = {"workflow_runs": runs}
    return resp


_RUN = {
    "conclusion": "success",
    "run_number": 7,
    "html_url": "https://github.com/x/runs/7",
    "created_at": "2026-12-01T10:00:00Z",
}


def test_queries_master_push_runs_only():
    with patch("requests.get", return_value=_response([_RUN])) as get:
        fetch_ci_status()
    params = get.call_args.kwargs["params"]
    assert params["branch"] == "master"
    assert params["event"] == "push"


def test_queries_the_tests_workflow():
    with patch("requests.get", return_value=_response([_RUN])) as get:
        fetch_ci_status()
    assert get.call_args.args[0].endswith("/actions/workflows/test.yml/runs")


def test_reports_latest_run():
    with patch("requests.get", return_value=_response([_RUN])):
        status = fetch_ci_status()
    assert status == {
        "status": "ok",
        "conclusion": "success",
        "run_number": 7,
        "url": "https://github.com/x/runs/7",
        "created_at": "2026-12-01",
    }


def test_failure_maps_to_error():
    with patch("requests.get", return_value=_response([{**_RUN, "conclusion": "failure"}])):
        assert fetch_ci_status()["status"] == "error"


def test_no_runs_is_unknown():
    with patch("requests.get", return_value=_response([])):
        assert fetch_ci_status()["status"] == "unknown"
