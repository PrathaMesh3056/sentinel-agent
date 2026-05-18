# src/agent/tools.py
import sys
sys.path.insert(0, "src")
import json
import os
from langchain_core.tools import tool
from storage.event_store import save_event, get_all_events, DB_PATH
from storage.frame_index import query_by_object, query_by_time_range, query_by_location, query_natural, format_results
from alerts.alert_engine import evaluate_alerts, ALERT_RULES
from models import FrameAnalysis, DetectedObject
from dotenv import load_dotenv

load_dotenv()
ALERT_LOG_PATH = "outputs/alert_log.json"


def _append_alert_log(alert_data: dict):
    os.makedirs("outputs", exist_ok=True)
    existing = []
    if os.path.exists(ALERT_LOG_PATH):
        with open(ALERT_LOG_PATH, "r") as f:
            try:
                existing = json.load(f)
            except Exception:
                existing = []
    existing.append(alert_data)
    with open(ALERT_LOG_PATH, "w") as f:
        json.dump(existing, f, indent=2)


@tool
def log_security_event(
    frame_id: int,
    timestamp: str,
    location: str,
    objects_json: str,
    activity: str,
    concern_level: str,
    flags_json: str,
) -> str:
    """Log a detected security event to the database.
    Call this for every frame that contains any notable object or activity.
    objects_json: JSON array like [{"type":"vehicle","color":"blue","detail":"Ford F150","count":1}]
    flags_json: JSON array like ["after_hours","loitering"]
    Returns the assigned event ID."""
    try:
        objects = [DetectedObject(**o) for o in json.loads(objects_json)]
        flags = json.loads(flags_json)
    except Exception as e:
        return f"Error parsing inputs: {e}"

    analysis = FrameAnalysis(
        frame_id=frame_id,
        timestamp=timestamp,
        location_label=location,
        raw_description=activity,
        objects=objects,
        activity=activity,
        security_concern_level=concern_level,
        flags=flags,
    )
    alerts = evaluate_alerts(analysis)
    event_id = save_event(analysis, alert_triggered=len(alerts) > 0)

    if alerts:
        for alert in alerts:
            _append_alert_log(alert.model_dump())

    return f"Event logged with ID {event_id}. Alerts triggered: {len(alerts)}"


@tool
def check_alert_rules(
    timestamp: str,
    location: str,
    objects_json: str,
    flags_json: str,
) -> str:
    """Check if the current frame triggers any security alerts.
    Returns JSON with triggered alerts or confirmation of no alerts."""
    try:
        objects = [DetectedObject(**o) for o in json.loads(objects_json)]
        flags = json.loads(flags_json)
    except Exception as e:
        return f"Error parsing inputs: {e}"

    analysis = FrameAnalysis(
        frame_id=0,
        timestamp=timestamp,
        location_label=location,
        raw_description="",
        objects=objects,
        activity="",
        security_concern_level="low",
        flags=flags,
    )
    alerts = evaluate_alerts(analysis)

    if not alerts:
        return json.dumps({"alerts": [], "message": "No alerts triggered."})

    return json.dumps({
        "alerts": [a.model_dump() for a in alerts],
        "message": f"{len(alerts)} alert(s) triggered.",
    })


@tool
def query_events(query_type: str, query_value: str) -> str:
    """Query the frame index for historical security events.
    query_type options:
      - 'object': search by object keyword (e.g. 'blue truck', 'person')
      - 'time_range': JSON string {"start":"23:00","end":"01:00"}
      - 'location': location name (e.g. 'main gate')
      - 'natural': free text search
    Returns formatted list of matching events."""
    try:
        if query_type == "object":
            rows = query_by_object(query_value)
        elif query_type == "time_range":
            params = json.loads(query_value)
            rows = query_by_time_range(params["start"], params["end"])
        elif query_type == "location":
            rows = query_by_location(query_value)
        else:
            rows = query_natural(query_value)
        return format_results(rows)
    except Exception as e:
        return f"Query error: {e}"


@tool
def generate_session_summary(total_frames: int, alert_count: int, unique_objects_json: str) -> str:
    """Generate a human-readable security summary for the session.
    Call this at the very end after all frames are processed.
    Returns a 2-3 sentence summary suitable for a property owner."""
    try:
        unique_objects = json.loads(unique_objects_json)
    except Exception:
        unique_objects = []

    obj_str = ", ".join(unique_objects) if unique_objects else "no notable objects"
    summary = (
        f"Today's drone monitoring session processed {total_frames} frames. "
        f"Detected objects include: {obj_str}. "
        f"A total of {alert_count} security alert(s) were triggered during this session."
    )

    os.makedirs("outputs", exist_ok=True)
    with open("outputs/daily_summary.txt", "w") as f:
        f.write(summary)

    return summary


AGENT_TOOLS = [log_security_event, check_alert_rules, query_events, generate_session_summary]
