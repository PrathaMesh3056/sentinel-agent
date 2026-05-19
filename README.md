# Drone Security Analyst Agent

AI-powered drone monitoring system that processes real video frames and telemetry
to detect security events, generate real-time alerts, and provide a queryable
event history with natural language Q&A.

Built for the FlytBase AI Engineer Assignment.

---

## How It Works

```
Real MP4 Video (drone/CCTV footage)
  ↓ OpenCV extracts 15 evenly spaced frames
  ↓ Each frame → meta-llama/llama-4-scout-17b-16e-instruct (vision model)
  ↓ meta-llama/llama-4-scout-17b-16e-instruct analyses actual pixels → structured JSON
    (object type, color, detail, activity, flags, concern level)
        ↓
  gemini-3.1-flash-lite — LangChain ReAct Agent
  reasons about each frame, calls tools:
    → log_security_event   (writes to SQLite)
    → check_alert_rules    (fires alerts if rules met)
    → query_events         (queries frame history)
    → generate_session_summary (end-of-session digest)
        ↓
  SQLite FTS5 stores all events
  Queryable by object, color, time, location, or free text
        ↓
  Outputs: event_log.json, alert_log.json, daily_summary.txt
        ↓
  Interactive Q&A mode — ask natural language questions
  about what happened during the patrol (Gemini provides context-aware answers)
```

**Fallback:** If no MP4 is provided, the system falls back to text simulation
mode (25 raw sensor tags → Gemini generates full analysis).

---

## Architecture

```
src/
├── models.py                  ← Shared Pydantic data models
├── main.py                    ← Pipeline orchestrator + Q&A mode
├── simulator/
│   ├── telemetry_simulator.py ← 25-frame GPS/altitude/location stream
│   └── video_simulator.py     ← 25-frame raw sensor tags (fallback mode)
├── vision/
│   ├── object_extractor.py    ← Gemini: raw tag → structured analysis (fallback)
│   └── video_processor.py     ← OpenCV + meta-llama/llama-4-scout-17b-16e-instruct vision (video mode)
├── agent/
│   ├── agent.py               ← LangChain ReAct agent (gemini-3.1-flash-lite)
│   ├── context_manager.py     ← Rolling session memory (last 5 frames)
│   └── tools.py               ← 4 agent tools: log, alert, query, summarize
├── storage/
│   ├── event_store.py         ← SQLite schema + event persistence
│   └── frame_index.py         ← Query by object/color/time/location/free text
└── alerts/
    └── alert_engine.py        ← 6-rule deterministic alert engine
```

---

## Setup

### 1. Install uv
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.cargo/env
```

### 2. Clone and install dependencies
```bash
git clone https://github.com/PrathaMesh3056/sentinel-agent.git
cd drone-security-agent
uv sync
```

### 3. Configure API keys
```bash
cp .env.example .env
```

Edit `.env` and add your keys:
```
GEMINI_API_KEY=<VALID_GEMINI_KEY>
GROQ_API_KEY=<VALID_GROQ_KEY>
USE_VIDEO=false
VIDEO_PATH=data/security_footage.mp4
```

**Get free API keys:**
- Gemini: https://aistudio.google.com/app/apikey
- Groq: https://console.groq.com/keys

### 4. Add a video file (optional but recommended)
Place any MP4 security/drone footage at `data/security_footage.mp4` then set
`USE_VIDEO=true` in `.env`.

Free CCTV sample videos: https://www.pexels.com/search/videos/security+camera/

---

## Run

```bash
# Full session (video or text simulation based on USE_VIDEO in .env)
uv run python src/main.py

# Q&A only (uses events from previous run stored in SQLite)
uv run python src/main.py --qa
```

---

## Test

```bash
uv run pytest tests/ -v
# Expected: 16 passed
```

### Test coverage

| Test file | Tests | What is validated |
|---|---|---|
| test_simulator.py | 5 | 25 frames generated, frame IDs match telemetry, descriptions present, location labels valid |
| test_alerts.py | 5 | Loitering → HIGH, midnight → CRITICAL, unknown individual → CRITICAL, repeated vehicle → MEDIUM, location in alert message |
| test_storage.py | 3 | Event saved and retrieved from SQLite, location query returns results, no false positives on empty search |
| test_video_processor.py | 3 | Frame base64 encoding valid, missing video file handled gracefully, location label cycling correct |

All tests run offline — no API calls are made during the test suite.
Alert engine and storage layer are tested with fixture data defined in `tests/conftest.py`.

---

## Sample Output

**Vision analysis — meta-llama/llama-4-scout-17b-16e-instruct sees actual video frame:**
```json
{
  "frame_id": 1,
  "timestamp": "23:28",
  "location_label": "garage",
  "objects": [
    {"type": "vehicle", "color": "white", "detail": "sedan", "count": 1},
    {"type": "vehicle", "color": "black", "detail": "SUV", "count": 1},
    {"type": "vehicle", "color": "silver", "detail": "SUV", "count": 1}
  ],
  "activity": "Vehicles are parked in a garage with no people or movement observed.",
  "security_concern_level": "low",
  "flags": ["after_hours"]
}
```

**Alert fired:**
```
[CRITICAL] 00:01 | Midnight activity detected near main gate at 00:01
[HIGH]     23:30 | Person detected after hours at main gate at 23:30
[MEDIUM]   23:28 | Suspicious vehicle activity at garage at 23:28
```

**Q&A query:**
```
Your question: number of white cars at midnight
╭─────────────────────────────────────────────────── Agent Answer ────────────────────────────────────────────────────╮
│ At midnight (23:56), there were 2 white vehicles (sedans) detected in the parking lot.                              │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

---

## Alert Rules (6 rules)

| Rule | Severity | Trigger |
|---|---|---|
| midnight_intrusion | CRITICAL | Any object detected between 00:00–03:59 |
| unknown_individual | CRITICAL | Flag: unknown_individual |
| loitering | HIGH | Flag: loitering |
| after_hours_person | HIGH | Person detected between 22:00–05:59 |
| repeated_vehicle | MEDIUM | Vehicle with repeated_appearance flag |
| after_hours_vehicle | MEDIUM | Suspicious vehicle after hours |

---

## Modes

| Mode | Vision model | When used |
|---|---|---|
| Video mode | meta-llama/llama-4-scout-17b-16e-instruct (real image analysis) | USE_VIDEO=true + MP4 present |
| Text simulation | gemini-3.1-flash-lite (text inference) | USE_VIDEO=false or no MP4 |

Both modes produce identical `FrameAnalysis` objects — the agent, alerts,
and storage layer are unaware of which mode is running.

---

## AI Tools Used

| Tool | Role |
|---|---|
| Claude | Architecture, all code generation, prompt engineering, debugging |
| meta-llama/llama-4-scout-17b-16e-instruct | Vision — analyses real video frames, extracts objects + colors |
| gemini-3.1-flash-lite | Agent reasoning, text simulation, Q&A |
| LangChain | ReAct agent framework |
| SQLite FTS5 | Frame indexing and natural language querying |

---

## Design Decisions

**Why meta-llama/llama-4-scout-17b-16e-instruct for vision?**
Free tier with 14,400 RPD. Supports real image input via base64. Replaced the
deprecated LLaVA model. Produces accurate color and object detection from
top-down drone/CCTV angles.

**Why gemini-3.1-flash-lite for agent reasoning?**
500 RPD free tier. Text-only but sufficient for agent reasoning, tool calling,
and Q&A since vision is handled separately by Groq.

**Why SQLite FTS5 over ChromaDB?**
Zero external dependencies. Built into Python's sqlite3. Direct LIKE queries
on objects_json handle color/type searches reliably without embedding overhead.

**Why LangChain ReAct over a simple chain?**
Agent adapts per frame — skips empty frames, calls multiple tools on complex
frames, switches to Q&A mode. A fixed chain can't handle this variability.

---

## What I Would Improve With More Time

- Real RTSP stream ingestion via OpenCV instead of pre-recorded MP4
- YOLOv8 bounding boxes before VLM for precise object localisation
- Alert deduplication (cooldown per rule per location)
- ChromaDB semantic layer for similarity-based queries
- Redis pub/sub for real-time alert streaming to a dashboard
- Whisper audio anomaly detection
- Docker container for one-command deployment

---

## Repository Structure

```
drone-security-agent/
├── src/                   Application source code
├── tests/                 16 pytest tests
├── data/                  Place security_footage.mp4 here
├── outputs/               Runtime-generated (gitignored)
├── docs/
│   ├── report.md          Technical report
│   └── architecture_diagram.png
├── .env.example           API key template
├── pyproject.toml         Dependencies
└── README.md              This file
```
