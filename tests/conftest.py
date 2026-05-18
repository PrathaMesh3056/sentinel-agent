# tests/conftest.py
import sys
import os
sys.path.insert(0, "src")
os.environ["DB_PATH"] = ":memory:"

import pytest
from models import VideoFrame, TelemetryFrame, FrameAnalysis, DetectedObject


@pytest.fixture
def midnight_loiterer_frame():
    return VideoFrame(
        frame_id=8,
        timestamp="00:01",
        location_label="main gate",
        description="A person standing at the main gate, not moving. Has been there for several minutes.",
        objects_present=["person"],
    )

@pytest.fixture
def midnight_loiterer_telem():
    return TelemetryFrame(
        frame_id=8, timestamp="00:01",
        lat=20.0112, lon=73.7857, altitude_m=30.0,
        location_label="main gate",
    )

@pytest.fixture
def daytime_delivery_frame():
    return VideoFrame(
        frame_id=23,
        timestamp="05:00",
        location_label="main gate",
        description="Garbage collection truck at main gate briefly.",
        objects_present=["vehicle"],
    )

@pytest.fixture
def blue_truck_analysis():
    return FrameAnalysis(
        frame_id=1,
        timestamp="23:01",
        location_label="garage",
        raw_description="Blue Ford F150 pickup truck parked near garage entrance.",
        objects=[DetectedObject(type="vehicle", color="blue", detail="Ford F150 pickup", count=1)],
        activity="Blue Ford F150 parked at garage entrance",
        security_concern_level="medium",
        flags=["after_hours"],
    )

@pytest.fixture
def loitering_analysis():
    return FrameAnalysis(
        frame_id=8,
        timestamp="00:01",
        location_label="main gate",
        raw_description="Person standing at main gate, not moving.",
        objects=[DetectedObject(type="person", color=None, detail="standing still", count=1)],
        activity="Person loitering at main gate",
        security_concern_level="high",
        flags=["after_hours", "loitering"],
    )

@pytest.fixture
def unknown_individual_analysis():
    return FrameAnalysis(
        frame_id=11,
        timestamp="00:30",
        location_label="side entrance",
        raw_description="Unknown individual approaching side entrance.",
        objects=[DetectedObject(type="person", color=None, detail="face not visible", count=1)],
        activity="Unknown individual at side entrance",
        security_concern_level="critical",
        flags=["after_hours", "unknown_individual"],
    )

@pytest.fixture
def repeated_vehicle_analysis():
    return FrameAnalysis(
        frame_id=7,
        timestamp="23:58",
        location_label="garage",
        raw_description="Blue Ford F150 has returned for a third time today.",
        objects=[DetectedObject(type="vehicle", color="blue", detail="Ford F150", count=1)],
        activity="Blue Ford F150 third appearance",
        security_concern_level="medium",
        flags=["after_hours", "repeated_appearance"],
    )
