# src/vision/object_extractor.py
import sys
sys.path.insert(0, "src")
import json
import os
from models import VideoFrame, TelemetryFrame, FrameAnalysis, DetectedObject
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
GEMINI_MODEL = "gemini-3.1-flash-lite"


EXTRACTION_PROMPT = """You are a drone security analyst AI. You are receiving a raw sensor tag
from a drone camera — this is NOT a full description, it is a minimal hint about
what the sensor detected. Your job is to generate a full security analysis.

Raw sensor input: "{description}"
Timestamp: {timestamp}
Location: {location_label}

Based on this input, generate a complete security analysis. You must infer:
- What specific objects are likely present (type, color, detail)
- What activity is occurring
- The security concern level
- Which flags apply

Return ONLY valid JSON, no markdown, no explanation, no code fences:
{{
  "objects": [
    {{"type": "vehicle|person|animal|unknown", "color": "inferred color or null", "detail": "specific detail you infer", "count": 1}}
  ],
  "activity": "one full sentence describing what is happening at this location",
  "security_concern_level": "low|medium|high|critical",
  "flags": []
}}

Flag rules — include ONLY if applicable:
- "after_hours": timestamp hour is 22, 23, 0, 1, 2, 3, 4, or 5
- "loitering": sensor tag suggests person standing still or not moving
- "repeated_appearance": sensor tag says "second time", "third time", "returned", "again"
- "unknown_individual": sensor tag mentions hidden face, hooded, unidentified, approaching

Return empty objects array only if sensor tag clearly indicates nothing is present.
Always return valid JSON. Do not copy the raw sensor tag into your activity field — write a real sentence."""


def extract_objects(video_frame: VideoFrame, telem: TelemetryFrame) -> FrameAnalysis:
    prompt = EXTRACTION_PROMPT.format(
        description=video_frame.description,
        timestamp=video_frame.timestamp,
        location_label=video_frame.location_label,
    )

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        raw = response.text.strip()

        # Strip markdown code fences if Gemini adds them
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)

    except Exception as e:
        # Fallback: minimal safe analysis
        data = {
            "objects": [],
            "activity": f"Sensor detected activity at {video_frame.location_label}.",
            "security_concern_level": "low",
            "flags": [],
        }

    objects = [DetectedObject(**obj) for obj in data.get("objects", [])]

    # Always auto-apply after_hours flag based on timestamp hour
    hour = int(video_frame.timestamp.split(":")[0])
    flags = data.get("flags", [])
    if hour >= 22 or hour <= 5:
        if "after_hours" not in flags:
            flags.append("after_hours")

    return FrameAnalysis(
        frame_id=video_frame.frame_id,
        timestamp=video_frame.timestamp,
        location_label=video_frame.location_label,
        raw_description=video_frame.description,
        objects=objects,
        activity=data.get("activity", ""),
        security_concern_level=data.get("security_concern_level", "low"),
        flags=flags,
    )
