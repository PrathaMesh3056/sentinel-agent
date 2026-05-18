# src/agent/context_manager.py
import sys
sys.path.insert(0, "src")
import json
from models import FrameAnalysis, AlertRecord


class SessionContext:
    """Maintains rolling session state for the agent."""

    def __init__(self, window_size: int = 5):
        self.window_size = window_size
        self.recent_analyses: list[FrameAnalysis] = []
        self.all_alerts: list[AlertRecord] = []
        self.vehicle_appearances: dict[str, int] = {}  # "blue vehicle" -> count
        self.total_frames = 0

    def add_frame(self, analysis: FrameAnalysis):
        self.recent_analyses.append(analysis)
        if len(self.recent_analyses) > self.window_size:
            self.recent_analyses.pop(0)
        self.total_frames += 1

        # Track vehicle appearances
        for obj in analysis.objects:
            if obj.type == "vehicle":
                key = f"{obj.color or 'unknown'} {obj.detail or obj.type}".strip()
                self.vehicle_appearances[key] = self.vehicle_appearances.get(key, 0) + 1

    def add_alert(self, alert: AlertRecord):
        self.all_alerts.append(alert)

    def get_recent_summary(self) -> str:
        if not self.recent_analyses:
            return "No previous frames."
        lines = []
        for a in self.recent_analyses[-3:]:
            obj_str = ", ".join(f"{o.color or ''} {o.type}".strip() for o in a.objects) or "nothing"
            lines.append(f"  Frame {a.frame_id} ({a.timestamp}, {a.location_label}): {obj_str}")
        return "\n".join(lines)

    def get_vehicle_report(self) -> str:
        if not self.vehicle_appearances:
            return "No vehicles tracked yet."
        return ", ".join(f"{k}: {v}x" for k, v in self.vehicle_appearances.items())

    def to_agent_context(self) -> str:
        return (
            f"Total frames processed: {self.total_frames}\n"
            f"Total alerts triggered: {len(self.all_alerts)}\n"
            f"Vehicle appearances today: {self.get_vehicle_report()}\n"
            f"Recent frames:\n{self.get_recent_summary()}"
        )
