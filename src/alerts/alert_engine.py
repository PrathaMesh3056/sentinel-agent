# src/alerts/alert_engine.py
import sys
sys.path.insert(0, "src")
import json
from models import FrameAnalysis, AlertRecord


ALERT_RULES = [
    {
        "id": "midnight_intrusion",
        "check": lambda a: any(a.timestamp.startswith(h) for h in ["00:", "01:", "02:", "03:"]) and len(a.objects) > 0,
        "severity": "CRITICAL",
        "template": "Midnight activity detected near {location} at {timestamp}",
    },
    {
        "id": "unknown_individual",
        "check": lambda a: "unknown_individual" in a.flags,
        "severity": "CRITICAL",
        "template": "Unidentified individual near {location} at {timestamp}",
    },
    {
        "id": "loitering",
        "check": lambda a: "loitering" in a.flags,
        "severity": "HIGH",
        "template": "Person loitering at {location}, {timestamp}",
    },
    {
        "id": "after_hours_person",
        "check": lambda a: "after_hours" in a.flags and any(o.type == "person" for o in a.objects),
        "severity": "HIGH",
        "template": "Person detected after hours at {location} at {timestamp}",
    },
    {
        "id": "repeated_vehicle",
        "check": lambda a: "repeated_appearance" in a.flags and any(o.type == "vehicle" for o in a.objects),
        "severity": "MEDIUM",
        "template": "Vehicle has appeared multiple times today near {location}",
    },
    {
        "id": "after_hours_vehicle",
        "check": lambda a: "after_hours" in a.flags and any(o.type == "vehicle" for o in a.objects) and a.security_concern_level in ["high", "critical"],
        "severity": "MEDIUM",
        "template": "Suspicious vehicle activity at {location} at {timestamp}",
    },
]


def evaluate_alerts(analysis: FrameAnalysis) -> list[AlertRecord]:
    triggered = []
    for rule in ALERT_RULES:
        try:
            if rule["check"](analysis):
                msg = rule["template"].format(
                    location=analysis.location_label,
                    timestamp=analysis.timestamp,
                )
                triggered.append(AlertRecord(
                    frame_id=analysis.frame_id,
                    timestamp=analysis.timestamp,
                    location=analysis.location_label,
                    severity=rule["severity"],
                    rule_id=rule["id"],
                    message=msg,
                ))
        except Exception:
            continue
    return triggered
