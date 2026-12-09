"""AWS Lambda handler for the spot curve bootstrapping endpoint.

API Gateway (REST API) passes the request as:

    {
        "httpMethod": "POST",
        "body": "{\"par_yields\": {\"1Y\": 4.80, ...}}"
    }

We parse the body, validate, call bootstrap_spot_curve, and return the
standard Lambda-proxy integration response shape. Bad requests (invalid
JSON, missing or malformed fields) map to 400; unexpected failures map to
a generic 500. The exception detail goes to the logs (CloudWatch), never
to the client.
"""

import json
import logging

from bootstrap import bootstrap_spot_curve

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

    par_yields = body.get("par_yields")
    if not isinstance(par_yields, dict) or not par_yields:
        return _response(400, {"error": "par_yields must be a non-empty object"})

    try:
        spot_curve = bootstrap_spot_curve(par_yields)
    except Exception:
        logger.exception("spot-curve bootstrap failed")
        return _response(500, {"error": "internal error"})
    return _response(200, {"spot_curve": spot_curve})
