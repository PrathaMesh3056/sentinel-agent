# src/simulator/video_simulator.py
import sys
sys.path.insert(0, "src")
from models import VideoFrame
from typing import Generator


# Raw scene tags only — short sensor-level hints, no full descriptions.
# The VLM/LLM must generate all object details, activity, flags, and
# concern level from this minimal input alone.
VIDEO_DATA = [
    (0,  "23:00", "main gate",    "empty area, lights on"),
    (1,  "23:01", "garage",       "large pickup truck parked"),
    (2,  "23:02", "parking lot",  "two stationary cars"),
    (3,  "23:03", "garage",       "same pickup truck still present"),
    (4,  "23:04", "side entrance","sedan briefly stopped"),
    (5,  "23:30", "main gate",    "van parked, person outside"),
    (6,  "23:45", "garage",       "pickup truck returned second time"),
    (7,  "23:58", "garage",       "pickup truck third appearance tonight"),
    (8,  "00:01", "main gate",    "person standing still, not moving"),
    (9,  "00:02", "main gate",    "same person still at gate"),
    (10, "00:15", "parking lot",  "sedan seen again second time"),
    (11, "00:30", "side entrance","individual approaching, face hidden"),
    (12, "00:45", "main gate",    "area clear"),
    (13, "01:00", "perimeter",    "animal near fence"),
    (14, "01:15", "parking lot",  "sedan parked third time tonight"),
    (15, "01:30", "garage",       "garage empty"),
    (16, "01:45", "perimeter",    "perimeter clear"),
    (17, "02:00", "side entrance","person in dark clothing hooded"),
    (18, "02:15", "side entrance","same hooded individual still present"),
    (19, "02:30", "main gate",    "main gate clear"),
    (20, "03:00", "perimeter",    "no activity detected"),
    (21, "03:30", "perimeter",    "perimeter scan nominal"),
    (22, "04:00", "parking lot",  "parking lot empty"),
    (23, "05:00", "main gate",    "large truck briefly stopped"),
    (24, "06:00", "main gate",    "security personnel arrived"),
]


def get_video_stream() -> Generator[VideoFrame, None, None]:
    for row in VIDEO_DATA:
        yield VideoFrame(
            frame_id=row[0],
            timestamp=row[1],
            location_label=row[2],
            description=row[3],   # raw scene tag only — LLM generates the rest
            objects_present=[],   # intentionally empty — LLM must discover objects
        )
