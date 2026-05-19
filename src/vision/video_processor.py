# src/vision/video_processor.py
# Extracts frames from a real MP4 video file and analyses them using
# Groq LLaVA vision model. Returns the same FrameAnalysis objects as
# the text-based object_extractor.py so the rest of the pipeline is unchanged.

import sys
sys.path.insert(0, "src")
import cv2
import base64
import json
import os
from groq import Groq
from models import VideoFrame, TelemetryFrame, FrameAnalysis, DetectedObject
from dotenv import load_dotenv

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

LOCATION_LABELS = [
    "main gate", "garage", "parking lot", "side entrance", "perimeter"
]

VISION_PROMPT = """You are a drone security analyst AI reviewing a real security camera frame.
Analyse this image carefully and identify all security-relevant objects and activities.

Location context: {location_label}
Timestamp: {timestamp}

Return ONLY valid JSON, no markdown, no explanation, no code fences:
{{
  "objects": [
    {{"type": "vehicle|person|animal|unknown", "color": "observed color or null", "detail": "specific observed detail", "count": 1}}
  ],
  "activity": "one full sentence describing exactly what you see happening in this frame",
  "security_concern_level": "low|medium|high|critical",
  "flags": []
}}

Flag rules — include ONLY if applicable:
- "after_hours": timestamp hour is 22, 23, 0, 1, 2, 3, 4, or 5
- "loitering": person appears stationary, standing still, or lingering
- "repeated_appearance": not applicable for single frames — omit
- "unknown_individual": person whose face or identity is not clearly visible

If the frame is empty or shows only infrastructure with no people or vehicles, return empty objects array.
Always return valid JSON."""


def encode_frame_to_base64(frame) -> str:
    """Convert an OpenCV frame (numpy array) to base64 JPEG string."""
    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return base64.b64encode(buffer).decode("utf-8")


def analyse_frame_with_groq(
    frame_base64: str,
    frame_id: int,
    timestamp: str,
    location_label: str,
) -> FrameAnalysis:
    """Send a base64-encoded frame to Groq LLaVA and get structured analysis."""

    prompt = VISION_PROMPT.format(
        location_label=location_label,
        timestamp=timestamp,
    )

    try:
        response = groq_client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{frame_base64}",
                            },
                        },
                        {
                            "type": "text",
                            "text": prompt,
                        },
                    ],
                }
            ],
            max_tokens=512,
            temperature=0,
        )

        raw = response.choices[0].message.content.strip()

        # Strip markdown code fences if Groq adds them
        if "```" in raw:
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else parts[0]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)

    except Exception as e:
        print(f"  [Groq vision error frame {frame_id}]: {e}")
        data = {
            "objects": [],
            "activity": f"Frame {frame_id} at {location_label} — analysis unavailable.",
            "security_concern_level": "low",
            "flags": [],
        }

    objects = [DetectedObject(**obj) for obj in data.get("objects", [])]

    # Auto-apply after_hours flag based on timestamp
    hour = int(timestamp.split(":")[0])
    flags = data.get("flags", [])
    if hour >= 22 or hour <= 5:
        if "after_hours" not in flags:
            flags.append("after_hours")

    return FrameAnalysis(
        frame_id=frame_id,
        timestamp=timestamp,
        location_label=location_label,
        raw_description=f"[REAL FRAME] {data.get('activity', '')}",
        objects=objects,
        activity=data.get("activity", ""),
        security_concern_level=data.get("security_concern_level", "low"),
        flags=flags,
    )


def extract_frames_from_video(
    video_path: str,
    max_frames: int = 15,
    location_sequence: list[str] = None,
) -> list[tuple[str, str, str, str]]:
    """
    Extract evenly spaced frames from an MP4 video.
    Returns list of (frame_base64, frame_id, timestamp_str, location_label).
    max_frames: how many frames to extract (keep low to stay within rate limits)
    location_sequence: list of location labels to assign to frames in order.
                       If None, cycles through LOCATION_LABELS.
    """
    if location_sequence is None:
        location_sequence = LOCATION_LABELS

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video file: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration_seconds = total_frames / fps if fps > 0 else 0

    print(f"  Video: {total_frames} frames, {fps:.1f} FPS, {duration_seconds:.1f}s duration")
    print(f"  Extracting {max_frames} evenly spaced frames...")

    # Calculate which frame indices to extract
    if total_frames <= max_frames:
        frame_indices = list(range(total_frames))
    else:
        step = total_frames // max_frames
        frame_indices = [i * step for i in range(max_frames)]

    extracted = []
    start_hour = 23  # Simulate night patrol starting at 23:00

    for idx, frame_index in enumerate(frame_indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ret, frame = cap.read()

        if not ret:
            continue

        # Simulate timestamp based on position in video
        minutes_offset = int((idx / max_frames) * 420)  # spread over 7 hours
        total_minutes = start_hour * 60 + minutes_offset
        hour = (total_minutes // 60) % 24
        minute = total_minutes % 60
        timestamp = f"{hour:02d}:{minute:02d}"

        # Assign location label cycling through the sequence
        location = location_sequence[idx % len(location_sequence)]

        frame_base64 = encode_frame_to_base64(frame)
        extracted.append((frame_base64, idx, timestamp, location))

    cap.release()
    print(f"  Extracted {len(extracted)} frames successfully.")
    return extracted


def process_video_file(
    video_path: str,
    max_frames: int = 15,
) -> list[FrameAnalysis]:
    """
    Full pipeline: extract frames from MP4 → analyse each with Groq LLaVA.
    Returns list of FrameAnalysis objects ready for the agent pipeline.
    """
    print(f"\n[VIDEO MODE] Processing: {video_path}")

    frames_data = extract_frames_from_video(video_path, max_frames)
    analyses = []

    for frame_base64, frame_id, timestamp, location in frames_data:
        print(f"  Analysing frame {frame_id} | {timestamp} | {location}...")
        analysis = analyse_frame_with_groq(
            frame_base64=frame_base64,
            frame_id=frame_id,
            timestamp=timestamp,
            location_label=location,
        )
        analyses.append(analysis)
        print(f"    → {analysis.security_concern_level} | objects: {len(analysis.objects)} | flags: {analysis.flags}")

    return analyses
