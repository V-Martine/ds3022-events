"""Data Project 4: badge-reader files -> Lambda (Chalice) -> DynamoDB -> API.

Start from what you built on Mon 23 Nov (ds3022-events/s3_lambda/sensor-files/app.py):
the structure is the same. The API contract (paths, parameters, JSON shapes, status
codes) is in BRIEF.md: kit/check_project.py checks it exactly.

Keep the function name on_file: kit/local_lambda.py calls it.
"""
"""Badge-reader files -> Lambda (Chalice) -> DynamoDB -> API."""

import json
import logging
import os
from datetime import datetime, timezone

import boto3
from chalice import Chalice, NotFoundError

from chalicelib import model, validate


app = Chalice(app_name="access-events")
app.log.setLevel(logging.INFO)

BUCKET = os.environ.get("APP_BUCKET_NAME", "")
ACCESS_TABLE = os.environ.get("ACCESS_TABLE", "access")
FILELOG_TABLE = os.environ.get("FILELOG_TABLE", "file_log")

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")


@app.on_s3_event(bucket=BUCKET, events=["s3:ObjectCreated:*"], suffix=".json")
def on_file(event):
    """Process one upload, logging a traceback if the handler fails."""
    try:
        return _process_file(event)
    except Exception:
        app.log.exception("on_file failed for %s", event.key)
        raise  # Let the Lambda runner retry the event.


def _process_file(event):
    key = event.key
    app.log.info("New object s3://%s/%s", event.bucket, key)

    response = s3.get_object(Bucket=event.bucket, Key=key)
    raw = response["Body"].read()

    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        valid = []
        rejected = [{"index": None, "reason": "not valid JSON"}]
    else:
        valid, rejected = validate.split(document)

    if valid:
        table = dynamodb.Table(ACCESS_TABLE)
        for row in valid:
            for item in model.items_for(row):
                table.put_item(Item=item)

    if not valid:
        status = "rejected"
    elif rejected:
        status = "partial"
    else:
        status = "ok"

    log_file(key, status, len(valid), rejected)
    return {
        "status": status,
        "valid": len(valid),
        "rejected": len(rejected),
    }


def log_file(key, status, valid, rejected):
    """Write one processing-log row per file."""
    dynamodb.Table(FILELOG_TABLE).put_item(
        Item={
            "file_key": key,
            "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": status,
            "valid": valid,
            "rejected": len(rejected),
            "reasons": [row["reason"] for row in rejected[:10]],
        }
    )


@app.route("/buildings/{code}/access", methods=["GET"])
def building_access(code):
    """P1: Building accesses for one UTC day, oldest first."""
    raise NotImplementedError("P1")  # TODO D1


@app.route("/buildings/{code}/after-hours", methods=["GET"])
def building_after_hours(code):
    """Granted after-hours accesses for one UTC day."""
    raise NotImplementedError("after-hours")  # TODO D2


@app.route("/users/{user}/access", methods=["GET"])
def user_access(user):
    """P2: A user's latest accesses, newest first."""
    raise NotImplementedError("P2")  # TODO D3


@app.route("/events/{event_id}", methods=["GET"])
def get_event(event_id):
    """P3: Return one event by ID, or 404 if it is missing."""
    response = dynamodb.Table(ACCESS_TABLE).get_item(
        Key=model.event_key(event_id),
        ConsistentRead=True,
    )
    item = response.get("Item")
    if item is None:
        raise NotFoundError(f"Event {event_id} not found")
    return model.public(item)


@app.route("/files", methods=["GET"])
def files():
    """Return the processing log, newest first."""
    items = dynamodb.Table(FILELOG_TABLE).scan()["Items"]
    out = [
        {k: int(v) if k in ("valid", "rejected") else v for k, v in item.items()}
        for item in items
    ]
    return sorted(out, key=lambda row: row["processed_at"], reverse=True)