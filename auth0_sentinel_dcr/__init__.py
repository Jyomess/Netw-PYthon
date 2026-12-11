"""
Azure Function (Python v1 model, HTTP trigger) that receives Auth0 Log Streams
(custom webhook) and forwards the events to Microsoft Sentinel / Log Analytics
through the DCR-based Logs Ingestion API.

App settings:
  DCE_ENDPOINT        Logs ingestion endpoint (DCE URL, or the DCR's own endpoint)
  DCR_IMMUTABLE_ID    dcr-xxxxxxxx...
  STREAM_NAME         Stream declared in the DCR, must start with "Custom-"
  AUTH0_WEBHOOK_TOKEN Optional but recommended: the value configured as the
                      "Authorization Token" on the Auth0 custom webhook stream
  AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET
                      Optional service principal; otherwise managed identity /
                      DefaultAzureCredential is used.
The identity needs the "Monitoring Metrics Publisher" role on the DCR.
"""
import hmac
import json
import logging
import os

import azure.functions as func
from azure.core.exceptions import HttpResponseError
from azure.identity import ClientSecretCredential, DefaultAzureCredential
from azure.monitor.ingestion import LogsIngestionClient

DCE_ENDPOINT = os.environ.get("DCE_ENDPOINT")
DCR_IMMUTABLE_ID = os.environ.get("DCR_IMMUTABLE_ID")
STREAM_NAME = os.environ.get("STREAM_NAME", "Custom-Auth0_CL")
AUTH0_WEBHOOK_TOKEN = os.environ.get("AUTH0_WEBHOOK_TOKEN")

AZURE_TENANT_ID = os.environ.get("AZURE_TENANT_ID")
AZURE_CLIENT_ID = os.environ.get("AZURE_CLIENT_ID")
AZURE_CLIENT_SECRET = os.environ.get("AZURE_CLIENT_SECRET")

_client = None


def _get_client(endpoint: str) -> LogsIngestionClient:
    """Create the credential and client once per worker and reuse them."""
    global _client
    if _client is None:
        if AZURE_TENANT_ID and AZURE_CLIENT_ID and AZURE_CLIENT_SECRET:
            credential = ClientSecretCredential(
                AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET
            )
        else:
            credential = DefaultAzureCredential()
        _client = LogsIngestionClient(endpoint=endpoint, credential=credential)
    return _client


def _json_response(body: dict, status: int) -> func.HttpResponse:
    return func.HttpResponse(
        json.dumps(body), status_code=status, mimetype="application/json"
    )


def _parse_body(raw: str) -> list:
    """
    Accept every Auth0 webhook content format:
      JSON Array  -> [ {...}, {...} ]
      JSON Lines  -> {...}\n{...}\n
      JSON Object -> {...}
    plus a {"logs": [...]} wrapper. Raises ValueError on bad input.
    """
    raw = raw.strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        items = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        # JSON Lines: one object per line
        items = [json.loads(line) for line in raw.splitlines() if line.strip()]

    if len(items) == 1 and isinstance(items[0], dict) and isinstance(items[0].get("logs"), list):
        items = items[0]["logs"]

    events = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each log entry must be a JSON object.")
        # Auth0 wraps each event as {"log_id": ..., "data": {...}}
        data = item.get("data", item)
        if not isinstance(data, dict):
            raise ValueError("Log 'data' must be a JSON object.")
        if "log_id" in item and "log_id" not in data:
            data = {**data, "log_id": item["log_id"]}
        events.append(data)
    return events


def _authorized(req: func.HttpRequest) -> bool:
    if not AUTH0_WEBHOOK_TOKEN:
        return True
    supplied = req.headers.get("Authorization", "")
    if supplied.lower().startswith("bearer "):
        supplied = supplied[7:]
    return hmac.compare_digest(supplied.encode(), AUTH0_WEBHOOK_TOKEN.encode())


def main(req: func.HttpRequest) -> func.HttpResponse:
    if req.method != "POST":
        return _json_response({"error": "Method not allowed."}, 405)

    endpoint = DCE_ENDPOINT
    rule_id = DCR_IMMUTABLE_ID
    if not endpoint or not rule_id:
        logging.error("DCE_ENDPOINT and DCR_IMMUTABLE_ID must be set.")
        return _json_response({"error": "Function is not configured."}, 500)

    if not _authorized(req):
        logging.warning("Rejected request with missing or invalid Authorization header.")
        return _json_response({"error": "Unauthorized."}, 401)

    try:
        events = _parse_body(req.get_body().decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        logging.warning("Invalid payload: %s", e)
        return _json_response({"error": "Invalid JSON payload."}, 400)

    if not events:
        return _json_response({"error": "No logs found in the payload."}, 400)

    try:
        # upload() splits into <=1 MB gzip chunks itself and raises on failure.
        _get_client(endpoint).upload(rule_id=rule_id, stream_name=STREAM_NAME, logs=events)
    except HttpResponseError as e:
        logging.error("Logs Ingestion API rejected the upload: %s %s", e.status_code, e.message)
        # Non-2xx makes Auth0 retry the batch.
        return _json_response({"error": "Ingestion failed."}, 502)
    except Exception:
        logging.exception("Unexpected error while uploading logs.")
        return _json_response({"error": "Ingestion failed."}, 500)

    logging.info("Forwarded %d Auth0 events to stream %s.", len(events), STREAM_NAME)
    return _json_response({"message": "Logs received.", "count": len(events)}, 200)
