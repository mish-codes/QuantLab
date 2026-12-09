"""AWS Lambda handler for curve fitting.

API Gateway v2 (HTTP API) passes a simpler event than v1:
    {"version": "2.0", "body": "...", ...}

Accepts either model="nelson-siegel" or model="svensson".

POST body:
    {
        "model": "svensson",
        "maturities": [0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
        "yields": [4.80, 4.70, 4.50, 4.30, 4.15, 4.25, 4.45]
    }

Response:
    {
        "model": "svensson",
        "params": {...},
        "fitted": [...],
        "rmse": 0.04
    }
"""

import json
import logging

import numpy as np

from curve_fitting import fit_nelson_siegel, fit_svensson

logger = logging.getLogger(__name__)


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_body(event) -> dict | None:
    """Return the JSON request body as a dict, or None if it isn't a JSON object."""
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None
    return body if isinstance(body, dict) else None


def lambda_handler(event, context):
    body = _parse_body(event)
    if body is None:
        return _response(400, {"error": "request body must be valid JSON"})

    model = body.get("model", "nelson-siegel")
    maturities = body.get("maturities")
    yields = body.get("yields")

    if not isinstance(maturities, list) or not isinstance(yields, list):
        return _response(400, {"error": "maturities and yields must be arrays"})
    if len(maturities) != len(yields):
        return _response(400, {"error": "maturities and yields length mismatch"})
    if len(maturities) < 4:
        return _response(400, {"error": "need at least 4 observations to fit"})
    if model not in ("svensson", "nelson-siegel", "ns"):
        return _response(400, {"error": f"unknown model: {model!r}"})

    try:
        m_arr = np.array(maturities, dtype=float)
        y_arr = np.array(yields, dtype=float)
    except (TypeError, ValueError):
        return _response(400, {"error": "maturities and yields must be numbers"})

    try:
        fit = fit_svensson if model == "svensson" else fit_nelson_siegel
        params, fitted, rmse = fit(m_arr, y_arr)
    except Exception:
        logger.exception("curve fit failed")
        return _response(500, {"error": "internal error"})

    return _response(200, {
        "model": model,
        "params": params,
        "fitted": [round(float(v), 4) for v in fitted],
        "rmse": round(rmse, 4),
    })
