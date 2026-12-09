"""Cached GitHub Actions CI status: latest run of the Tests workflow on master."""
import requests
import streamlit as st

GITHUB_REPO = "mish-codes/QuantLab"
WORKFLOW_FILE = "test.yml"


@st.cache_data(ttl=300, show_spinner=False)
def fetch_ci_status() -> dict:
    """Return the status of the latest push-to-master run of the Tests workflow.

    Pull-request and working-branch runs are filtered out so the badge
    reflects what is deployed.
    """
    try:
        r = requests.get(
            f"https://api.github.com/repos/{GITHUB_REPO}/actions/workflows/{WORKFLOW_FILE}/runs",
            params={"branch": "master", "event": "push", "per_page": 1},
            timeout=10,
        )
        runs = r.json().get("workflow_runs", [])
        if runs:
            latest = runs[0]
            conclusion = latest.get("conclusion") or "in_progress"
            return {
                "status": "ok" if conclusion == "success" else "error" if conclusion == "failure" else "unknown",
                "conclusion": conclusion,
                "run_number": latest["run_number"],
                "url": latest["html_url"],
                "created_at": latest["created_at"][:10],
            }
    except Exception:
        pass
    return {"status": "unknown", "detail": ""}
