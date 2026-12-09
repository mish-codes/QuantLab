"""AWS Lambda handler for the forward-rate endpoint.

POST body: {"spot_curve": {"1Y": 4.0, "2Y": 5.0, ...}}
Response:  {"forward_curve": {"1Y-2Y": 6.0096, ...}}
"""

import json
import logging

from forward_rates import calculate_forward_rates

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

    spot_curve = body.get("spot_curve")
    if not isinstance(spot_curve, dict) or not spot_curve:
        return _response(400, {"error": "spot_curve must be a non-empty object"})

    try:
        forward_curve = calculate_forward_rates(spot_curve)
    except Exception:
        logger.exception("forward-rate calculation failed")
        return _response(500, {"error": "internal error"})
    return _response(200, {"forward_curve": forward_curve})
