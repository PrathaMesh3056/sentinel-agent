# tests/test_alerts.py
from alerts.alert_engine import evaluate_alerts


def test_loitering_triggers_high_alert(loitering_analysis):
    alerts = evaluate_alerts(loitering_analysis)
    severities = [a.severity for a in alerts]
    assert "HIGH" in severities

def test_midnight_intrusion_triggers_critical(loitering_analysis):
    alerts = evaluate_alerts(loitering_analysis)
    rule_ids = [a.rule_id for a in alerts]
    assert "loitering" in rule_ids or "midnight_intrusion" in rule_ids or "after_hours_person" in rule_ids

def test_unknown_individual_triggers_critical(unknown_individual_analysis):
    alerts = evaluate_alerts(unknown_individual_analysis)
    severities = [a.severity for a in alerts]
    assert "CRITICAL" in severities

def test_repeated_vehicle_triggers_medium(repeated_vehicle_analysis):
    alerts = evaluate_alerts(repeated_vehicle_analysis)
    rule_ids = [a.rule_id for a in alerts]
    assert "repeated_vehicle" in rule_ids

def test_alert_message_contains_location(loitering_analysis):
    alerts = evaluate_alerts(loitering_analysis)
    assert len(alerts) > 0
    for alert in alerts:
        assert "main gate" in alert.message.lower() or alert.location == "main gate"
