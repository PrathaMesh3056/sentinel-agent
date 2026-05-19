# Drone Security Analyst Agent — Technical Report

**Candidate:** Prathamesh Patil
**Assignment:** FlytBase AI Engineer — Take-Home Assignment
**Date:** May 2026
**Repository:** `https://github.com/PrathaMesh3056/sentinel-agent.git` *(private — assignments@flytbase.com added as contributor)*

> **Note:** The formatted PDF version of this report is submitted separately as `docs/Drone_Security_Analyst_Report.pdf` and is the primary submission document. This markdown file mirrors its content for in-repo reference.

---

## 0. Feature Specification

**Value to property owners:** A drone that monitors your property overnight should do more than record footage. This agent watches the drone feed in real time, recognises what it sees, remembers patterns across the night ("that vehicle appeared three times"), fires immediate alerts when something is wrong, and lets you ask questions about the session the next morning. You get a written log, an alert history, and a queryable record — without watching hours of footage yourself.

**Key requirements:**

1. **Real-time event detection** — Every video frame is analysed by an LLM within seconds of capture. Objects are classified, flags are assigned, and alerts fire immediately if rules are met.
2. **Cross-frame memory** — The agent tracks what has happened earlier in the session. A vehicle appearing for the third time is treated differently from its first appearance.
3. **Queryable event history** — All events are stored in a full-text-searchable index. A property owner can ask "what happened at the side entrance after midnight?" and get a direct answer.

---

## 1. System Architecture

![Architecture Diagram](architecture_diagram_updated.png)


The assignment asks for a drone-based security monitoring system that can:
- Process video frames from a drone patrol
- Extract meaningful security events from them
- Reason about those events using an AI agent
- Store, query, and summarise them

My approach breaks this into a pipeline with clear separation between stages:

```
raw sensor tag
    → LLM generates structured analysis
        → agent logs + evaluates alerts
            → SQLite stores everything
                → Q&A queries event history
```

The key design choice was to keep each stage independently testable. The simulator, the LLM extractor, the alert engine, and the storage layer are all separate modules with their own responsibilities. The agent only orchestrates — it does not contain business logic.

### Assumptions made

- **No real video frames are available.** The assignment permits text-based simulation. I built a sensor-tag simulator that provides only minimal 3–6 word hints per frame (e.g., `"person standing still, not moving"`), forcing the LLM to do real inference rather than extraction.
- **One night patrol.** 25 frames from 23:00 to 06:00 across five zones: main gate, garage, parking lot, side entrance, and perimeter.
- **After-hours window.** Any activity between 22:00 and 05:59 is flagged `after_hours` automatically, regardless of what the LLM returns.
- **Alerts are rule-based, not LLM-scored.** The LLM sets flags; the alert engine applies deterministic rules to those flags. This keeps alerts predictable and auditable.

---

## 2. Architecture

```
simulator/
  telemetry_simulator.py   → 25 GPS frames with timestamp + location
  video_simulator.py       → 25 raw sensor tags (no pre-written descriptions)

vision/
  object_extractor.py      → Gemini API call, JSON parse, flag augmentation

agent/
  agent.py                 → LangChain ReAct agent (gemini-3.1-flash-lite)
  context_manager.py       → Rolling window of last 5 frames
  tools.py                 → 4 tools the agent can call

storage/
  event_store.py           → SQLite schema with FTS5 virtual table
  frame_index.py           → Query by object, time range, location, or free text

alerts/
  alert_engine.py          → 6 deterministic alert rules

main.py                    → Orchestrates the pipeline, runs Q&A mode
```

The data flow per frame:

**Video mode (real MP4):**
1. OpenCV extracts 15 evenly spaced frames from the MP4 file
2. Each frame is base64-encoded and sent to meta-llama/llama-4-scout-17b-16e-instruct (vision model)
3. meta-llama/llama-4-scout-17b-16e-instruct analyses the actual pixels and returns structured JSON —
   object type, color, detail, activity sentence, concern level, flags
4. `main.py` passes the FrameAnalysis to SessionContext to update rolling state
5. If objects or flags are present, the LangChain agent is invoked
6. The agent calls `log_security_event` (writes to SQLite, evaluates alerts)
   and `check_alert_rules` if flags are set
7. Fired alerts are appended to `outputs/alert_log.json`

**Text simulation mode (fallback):**
1. `video_simulator` yields a raw sensor tag ("person standing still, not moving")
2. `object_extractor` sends it to gemini-3.1-flash-lite with a prompt that
   instructs the model to treat it as a minimal sensor hint and generate
   full analysis from scratch
3. Steps 4–7 are identical to video mode

---

## 3. Key Design Decisions

### 3.1 gemini-3.1-flash-lite instead of BLIP-2

BLIP-2 is a compelling choice for a production system with real video frames — it runs locally, requires no API key, and can process actual image data. For this prototype, it has a deal-breaking constraint: it requires a CUDA-capable GPU. This project needs to run on any developer machine, including CPU-only Windows laptops.

The initial design used GPT-4o-mini (OpenAI). That was changed to gemini-3.1-flash-lite for two reasons:

1. **Free tier headroom.** A 25-frame session with agent calls generates roughly 50–75 API requests. GPT-4o-mini requires a paid plan. gemini-3.1-flash-lite provides 500 requests per day on the free tier — more than enough.
2. **Structured JSON output.** Both models handle JSON generation reliably. gemini-3.1-flash-lite's outputs were accurate and did not require significant prompt engineering beyond the base schema instruction.

In a production system with real RTSP video streams, the right path is: OpenCV frame extraction → YOLO/SAM for detection → a VLM (Gemini Vision or BLIP-2) for scene understanding. This prototype demonstrates the reasoning and alert pipeline; the vision layer is intentionally abstracted.

### 3.2 SQLite FTS5 instead of ChromaDB

ChromaDB solves a different problem. It is a vector database — you query it with a sentence and get back semantically similar documents. That is useful for questions like *"show me frames similar to this described scene."*

The queries this system actually needs are:
- "What happened at the garage after midnight?" → time + location filter
- "When did a vehicle appear more than once?" → keyword `repeated_appearance` in flags
- "Was there any loitering?" → keyword search on activity text

All of these are answered correctly by FTS5 keyword search. SQLite FTS5 is built into Python's standard `sqlite3` module — no Docker, no install, no port conflicts. The entire database is a single file at `outputs/events.db`.

ChromaDB would be the right choice if the system needed to answer questions like *"find frames similar in description to the hooded individual at the side entrance"* — i.e., semantic recall by meaning rather than keywords. That is a real future improvement.

### 3.3 LangChain ReAct agent instead of a simple sequential chain

A simple chain would look like:
```
extract_objects(frame) → log_event(result) → check_alerts(result)
```

This works for a fixed, linear sequence. The problem is that the agent's behaviour needs to vary per frame:

- An empty frame (nothing detected) should not call `log_security_event` at all.
- A frame with loitering should call `log_security_event` *and* `check_alert_rules`.
- A frame with a repeated vehicle should call `log_security_event`, `check_alert_rules`, and potentially `query_events` to confirm how many times the vehicle has appeared.
- At the end of the session, the agent should call `generate_session_summary`.
- In Q&A mode, the agent should call `query_events` with different parameters depending on what the user asks.

A ReAct agent handles all of these cases with the same code. The model reads the task, decides which tools to call and in what order, and executes them. A simple chain would require separate conditional logic for each case, which gets messy quickly.

LangChain's ReAct agent pattern was used (via `langgraph.prebuilt.create_react_agent`) — it is the current standard for agentic tool-calling loops in the LangChain ecosystem and gives the agent full control over which tools to call per frame.

---

## 4. AI Tools Used in Development

| Tool | How it was used |
|---|---|
| Claude (Anthropic) | Architecture design, all code generation, prompt engineering, debugging, this report |
| meta-llama/llama-4-scout-17b-16e-instruct | Vision model — analyses real video frames, extracts object colors and types |
| gemini-3.1-flash-lite | Agent reasoning, text simulation fallback, Q&A |
| Google AI Studio | API key generation, rate limit monitoring |

Claude wrote all the code in this project. I directed the architecture decisions, reviewed every file, debugged errors as they appeared (LangChain version changes, deprecated Google SDK, rate limit model selection), and iterated the design based on actual run output.

This is an honest account. The assignment specifically includes "AI tools used and how they helped" as a required section — using AI to help build an AI system is the point.

---

## 5. Actual Output from the Verified Run

**Run date:** 2026-05-19
**Duration:** approximately 8 minutes (rate limited at 15 RPM)

```
Events logged:   31
Alerts fired:    29
Frames total:    25
Model:           gemini-3.1-flash-lite
```

### 5.1 Sample LLM inference — raw tag to structured analysis

The sensor tag `"person standing still, not moving"` at 00:01 at main gate produced:

```json
{
  "frame_id": 8,
  "timestamp": "00:01",
  "location_label": "main gate",
  "raw_description": "An unidentified person is remaining stationary at the main gate,
                      potentially observing site access points.",
  "objects_json": "[{\"type\": \"person\", \"color\": \"unknown\",
                    \"detail\": \"individual wearing neutral-toned outer clothing
                                 standing motionless\", \"count\": 1}]",
  "security_concern_level": "medium",
  "flags_json": "[\"after_hours\", \"loitering\"]",
  "alert_triggered": 1
}
```

The model received only `"person standing still, not moving"` and inferred: person type, neutral-toned clothing detail, a full descriptive activity sentence, medium concern level, and both the `after_hours` and `loitering` flags. None of this was pre-written.

### 5.2 Sample LLM inference — vehicle pattern detection

The sensor tag `"pickup truck third appearance tonight"` at 23:58 at garage produced:

```json
{
  "flags_json": "[\"after_hours\", \"repeated_appearance\"]",
  "security_concern_level": "medium",
  "activity": "A pickup truck has made its third appearance at the garage tonight,
               suggesting a recurring pattern that warrants attention."
}
```

### 5.3 Alert log — selected entries

```
23:03  MEDIUM    garage         Vehicle has appeared multiple times today near garage
23:30  HIGH      main gate      Person loitering at main gate, 23:30
23:30  HIGH      main gate      Person detected after hours at main gate at 23:30
23:58  MEDIUM    garage         Suspicious vehicle activity at garage at 23:58
00:01  CRITICAL  main gate      Midnight activity detected near main gate at 00:01
00:01  HIGH      main gate      Person loitering at main gate, 00:01
00:30  CRITICAL  side entrance  Midnight activity detected near side entrance at 00:30
00:30  CRITICAL  side entrance  Unidentified individual near side entrance at 00:30
01:00  CRITICAL  perimeter      Midnight activity detected near perimeter at 01:00
02:00  CRITICAL  side entrance  Unidentified individual near side entrance at 02:00
02:15  HIGH      side entrance  Person loitering at side entrance, 02:15
```

29 alerts total across the session, including 8 CRITICAL-level events.

### 5.4 Q&A mode — live query example

After the session, the agent was asked:

```
Your question: when was the person loitering
```

The agent called `query_events` with `query_type="natural"` and returned the frames where loitering was logged, with timestamps and locations. The SQLite FTS5 index matched `loitering` against the `flags_json` and `activity` columns.

---

## 6. Test Suite

```
16 tests — 16 passed — 0 failures

tests/test_simulator.py      5 tests   frame count, ID matching, field validation
tests/test_alerts.py         5 tests   loitering trigger, midnight intrusion,
                                       unknown individual, repeated vehicle,
                                       location in alert message
tests/test_storage.py        3 tests   save + retrieve, query by location,
                                       empty result for no match
tests/test_video_processor.py 3 tests  base64 encoding valid, missing video handled,
                                       location label cycling correct
```

Tests do not call any LLM API. The alert engine and storage layer are fully testable offline with fixture data defined in `conftest.py`.

---

## 7. What I Would Improve With More Time

**Alert deduplication** — the current run fires multiple alerts for the same event across consecutive frames. A cooldown per rule per location (suppress same rule for same location for 5 minutes) would reduce noise significantly.

**Real video input.** The biggest gap is using actual image frames instead of sensor tags. The path is: OpenCV reads frames from an RTSP stream → YOLOv8 detects objects with bounding boxes → a vision-language model (Gemini Vision or a local BLIP-2 on GPU) generates the scene description → the rest of the pipeline is unchanged.

**Deduplication in the alert engine.** The current run fired 29 alerts for 25 frames. Several are legitimate duplicates — the same person loitering across two consecutive frames fires `loitering` twice. A cooldown per rule per location (e.g., suppress the same rule for the same location for 5 minutes) would reduce noise significantly.

**Semantic memory.** The FTS5 index does keyword search well. Adding a ChromaDB layer for embedding-based similarity would let the system answer questions like *"find frames similar to the 02:00 side entrance incident"* — useful for pattern detection across longer sessions.

**Real-time streaming.** Right now the pipeline is batch — process 25 frames, then show the alert table. In a real deployment, alerts should stream immediately. Redis pub/sub between the agent output and a WebSocket server, with a simple dashboard frontend, would achieve this.

**Audio anomaly detection.** Drones can carry microphones. Whisper running on audio from the drone feed could detect glass breaking, shouting, or vehicle engines — events that a camera might miss in low light.

**Containerisation.** A `Dockerfile` would make deployment a single `docker run` command instead of requiring Python 3.11+, uv, and a Gemini API key to all be configured manually.

---

## 8. Repository Structure Summary

```
sentinel-agent/
├── src/                   Application code
├── tests/                 16 pytest tests
├── data/                  Place security_footage.mp4 here
├── outputs/               Runtime-generated (events.db, alert_log.json, etc.)
├── docs/
│   ├── report.md                       This document
│   ├── Drone_Security_Analyst_Report.pdf  Primary PDF submission
│   └── architecture_diagram_updated.png   System architecture diagram
├── .env.example           Key template
├── pyproject.toml         uv dependencies
└── README.md              Setup and run instructions
```

**Run instructions:**
```bash
uv sync
# Add GEMINI_API_KEY to .env
uv run pytest tests/ -v      # 13 passed
uv run python src/main.py    # full session + Q&A mode
uv run python src/main.py --qa  # Q&A only (uses events from previous run)
```

## 10. Demo Video

Screen recording of the full agent run including:
- Real video frame extraction and meta-llama/llama-4-scout-17b-16e-instruct vision analysis
- Frame-by-frame agent processing with tool calls visible
- Alert table at session end
- Q&A mode demonstrating "white car" and location queries

Video link: 
*(Google Drive, view access enabled for anyone with the link)*
