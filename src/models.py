# src/models.py
from pydantic import BaseModel, Field
from typing import Optional


class TelemetryFrame(BaseModel):
    frame_id: int
    timestamp: str  # "HH:MM" format
    lat: float
    lon: float
    altitude_m: float
    location_label: str  # "main gate", "garage", "parking lot", "side entrance", "perimeter"


class DetectedObject(BaseModel):
    type: str  # "vehicle", "person", "animal", "unknown"
    color: Optional[str] = None
    detail: Optional[str] = None
    count: int = 1


class VideoFrame(BaseModel):
    frame_id: int
    timestamp: str
    location_label: str
    description: str  # raw scene tag from sensor — LLM generates full analysis from this
    objects_present: list[str]


class FrameAnalysis(BaseModel):
    frame_id: int
    timestamp: str
    location_label: str
    raw_description: str
    objects: list[DetectedObject] = Field(default_factory=list)
    activity: str = ""
    security_concern_level: str = "low"  # low, medium, high, critical
    flags: list[str] = Field(default_factory=list)
    # flags: "after_hours", "loitering", "repeated_appearance", "unknown_individual"


class AlertRecord(BaseModel):
    frame_id: int
    timestamp: str
    location: str
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    rule_id: str
    message: str


class EventRecord(BaseModel):
    id: Optional[int] = None
    frame_id: int
    timestamp: str
    location_label: str
    raw_description: str
    objects_json: str  # JSON string
    activity: str
    security_concern_level: str
    flags_json: str  # JSON string
    alert_triggered: int = 0
