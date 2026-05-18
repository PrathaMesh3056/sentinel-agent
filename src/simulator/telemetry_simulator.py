# src/simulator/telemetry_simulator.py
import sys
sys.path.insert(0, "src")
from models import TelemetryFrame
from typing import Generator


LOCATIONS = [
    "main gate", "garage", "parking lot", "side entrance", "perimeter"
]

# 25 frames starting at 23:00, one per minute
TELEMETRY_DATA = [
    (0,  "23:00", 20.0112, 73.7857, 30.0, "main gate"),
    (1,  "23:01", 20.0113, 73.7858, 31.0, "garage"),
    (2,  "23:02", 20.0114, 73.7859, 30.5, "parking lot"),
    (3,  "23:03", 20.0115, 73.7860, 29.8, "garage"),
    (4,  "23:04", 20.0116, 73.7861, 30.2, "side entrance"),
    (5,  "23:30", 20.0112, 73.7857, 30.0, "main gate"),
    (6,  "23:45", 20.0113, 73.7858, 31.0, "garage"),
    (7,  "23:58", 20.0114, 73.7859, 30.5, "garage"),
    (8,  "00:01", 20.0112, 73.7857, 30.0, "main gate"),
    (9,  "00:02", 20.0112, 73.7857, 30.1, "main gate"),
    (10, "00:15", 20.0115, 73.7860, 29.8, "parking lot"),
    (11, "00:30", 20.0116, 73.7861, 30.2, "side entrance"),
    (12, "00:45", 20.0112, 73.7857, 30.0, "main gate"),
    (13, "01:00", 20.0113, 73.7858, 31.0, "perimeter"),
    (14, "01:15", 20.0114, 73.7859, 30.5, "parking lot"),
    (15, "01:30", 20.0114, 73.7859, 30.5, "garage"),
    (16, "01:45", 20.0115, 73.7860, 29.8, "perimeter"),
    (17, "02:00", 20.0116, 73.7861, 30.2, "side entrance"),
    (18, "02:15", 20.0116, 73.7861, 30.3, "side entrance"),
    (19, "02:30", 20.0112, 73.7857, 30.0, "main gate"),
    (20, "03:00", 20.0113, 73.7858, 31.0, "perimeter"),
    (21, "03:30", 20.0114, 73.7859, 30.5, "perimeter"),
    (22, "04:00", 20.0115, 73.7860, 29.8, "parking lot"),
    (23, "05:00", 20.0116, 73.7861, 30.2, "main gate"),
    (24, "06:00", 20.0112, 73.7857, 30.0, "main gate"),
]


def get_telemetry_stream() -> Generator[TelemetryFrame, None, None]:
    for row in TELEMETRY_DATA:
        yield TelemetryFrame(
            frame_id=row[0],
            timestamp=row[1],
            lat=row[2],
            lon=row[3],
            altitude_m=row[4],
            location_label=row[5],
        )
