# Drone Security Analyst Agent

A drone monitoring system built for the FlytBase AI Engineer Assignment.
It simulates a drone patrol from 23:00 to 06:00 across five zones — main gate,
garage, parking lot, side entrance, and perimeter — and uses an LLM to analyse
each frame, log events, fire alerts, and answer follow-up questions.

---

## What it actually does

The drone flies 25 frames across one night patrol. For each frame the system:

1. **Reads a raw sensor tag** — a 3–6 word hint like `"person standing still, not moving"`. This is all the simulator provides.
2. **Sends it to Gemini** — the model generates the full analysis: object type, inferred detail, a plain-English activity sentence, security concern level, and applicable flags.
3. **Runs a LangChain/LangGraph agent** — the agent calls tools to log the event to SQLite and check alert rules.
4. **Fires alerts** based on 6 rules (loitering, midnight intrusion, unknown individual, etc.).
5. **Stores everything** in a SQLite database with FTS5 full-text search.

After all 25 frames, the agent generates a daily summary and enters an interactive Q&A mode where you can query the event history in plain English.

---

## Verified run results

From the last complete run on 2026-05-19:

```
Events logged:   31
Alerts fired:    29
Frames total:    25
```

Sample of what Gemini actually generated from a raw sensor tag:

```
Sensor tag:   "person standing still, not moving"
Timestamp:    00:01
Location:     main gate

Gemini output:
  objects:  person — "individual wearing neutral-toned outer clothing standing motionless"
  activity: "An unidentified person is remaining stationary at the main gate,
             potentially observing site access points."
  concern:  medium
  flags:    after_hours, loitering
```

Sample alerts fired:

```
00:01  CRITICAL  main gate     Midnight activity detected near main gate at 00:01
00:01  HIGH      main gate     Person detected after hours at main gate at 00:01
00:30  CRITICAL  side entrance Unidentified individual near side entrance at 00:30
00:15  MEDIUM    parking lot   Vehicle has appeared multiple times today near parking lot
```

---

## Project layout

```
FlytBase/
├── src/
│   ├── models.py                    Pydantic data models (shared across all modules)
│   ├── main.py                      Entry point — runs the full pipeline
│   ├── simulator/
│   │   ├── telemetry_simulator.py   25 GPS/altitude/timestamp frames
│   │   └── video_simulator.py       25 raw sensor tags (no pre-written descriptions)
│   ├── vision/
│   │   └── object_extractor.py      Calls Gemini, parses JSON, applies after_hours flag
│   ├── agent/
│   │   ├── agent.py                 LangGraph ReAct agent (Gemini 3.1 Flash Lite)
│   │   ├── context_manager.py       Keeps last 5 frames + vehicle appearance counts
│   │   └── tools.py                 4 tools: log_event, check_alerts, query_events, summary
│   ├── storage/
│   │   ├── event_store.py           SQLite schema + FTS5 virtual table
│   │   └── frame_index.py           Query by object / time range / location / free text
│   └── alerts/
│       └── alert_engine.py          6 rule-based alert definitions
├── tests/
│   ├── conftest.py                  Shared fixtures
│   ├── test_simulator.py            5 tests
│   ├── test_alerts.py               5 tests
│   └── test_storage.py              3 tests
├── outputs/                         Created at runtime
│   ├── events.db                    SQLite database
│   ├── event_log.json               All events as JSON
│   ├── alert_log.json               Fired alerts as JSON
│   └── daily_summary.txt            Plain-English session summary
├── .env                             Your GEMINI_API_KEY goes here
├── .env.example
└── pyproject.toml
```

---

## Setup

**Requirements:** Python 3.11+, uv

```bash
# Install uv if you don't have it
winget install astral-sh.uv          # Windows
curl -LsSf https://astral.sh/uv/install.sh | sh  # Mac/Linux

# Install dependencies
cd FlytBase
uv sync
```

Get a free Gemini API key at https://aistudio.google.com/app/apikey — no billing required.

```bash
# Add your key to .env
GEMINI_API_KEY=AIzaSy...your-key-here
```

---

## Running

```bash
# Run tests first
uv run pytest tests/ -v
# Expected: 13 passed

# Run the agent
uv run python src/main.py
```

The session takes 5–10 minutes. Most of that is the 15 RPM rate limit on the free Gemini tier.
After the session ends, type `y` to enter Q&A mode.

```
Your question: when was the person loitering
Your question: what vehicles appeared more than once
Your question: what happened at the side entrance
Type 'exit' to quit.
```

---

## Alert rules

| Rule ID | Severity | Fires when |
|---|---|---|
| `midnight_intrusion` | CRITICAL | Any object detected between 00:00 and 03:59 |
| `unknown_individual` | CRITICAL | Flag `unknown_individual` is set |
| `loitering` | HIGH | Flag `loitering` is set |
| `after_hours_person` | HIGH | Person detected between 22:00 and 05:59 |
| `repeated_vehicle` | MEDIUM | Vehicle with flag `repeated_appearance` |
| `after_hours_vehicle` | MEDIUM | Vehicle after hours with concern level high/critical |

---

## Tools the agent can call

| Tool | What it does |
|---|---|
| `log_security_event` | Writes the frame analysis to SQLite, evaluates alert rules |
| `check_alert_rules` | Returns which alert rules fire for given flags/objects |
| `query_events` | Searches the event store by object, time, location, or free text |
| `generate_session_summary` | Writes `daily_summary.txt`, returns a summary sentence |

---

## Tech stack

| Component | What's used |
|---|---|
| LLM (extraction) | Gemini 3.1 Flash Lite via `google.genai` SDK |
| LLM (agent) | Gemini 3.1 Flash Lite via `langchain-google-genai` |
| Agent framework | LangGraph `create_react_agent` (prebuilt) |
| Database | SQLite with FTS5 virtual table |
| Data models | Pydantic v2 |
| CLI output | Rich |
| Package manager | uv |
| Tests | pytest, 13 cases, no mocking of LLM |

**Why Gemini 3.1 Flash Lite?**
It's the only free-tier Gemini model with 500 requests/day. Every other free model caps at 20 RPD, which isn't enough for a 25-frame session with agent calls on top.

**Why raw sensor tags in the simulator?**
The point is to make the LLM do real work. If the simulator already says "Blue Ford F150 pickup truck parked near garage entrance", the LLM is just re-reading text. With "large pickup truck parked", the model has to infer colour, make, concern level, activity, and flags on its own.

**Why SQLite FTS5 instead of a vector database?**
Zero setup. FTS5 is built into Python's `sqlite3` module. The Q&A queries (by object, time, location, free text) all work well with keyword search. ChromaDB would be useful if the queries needed semantic similarity — that's a future improvement.

**Why LangGraph instead of a simple loop?**
Each frame needs multi-step reasoning: log the event, then separately evaluate alert rules, optionally query history for context. LangGraph handles the tool call loop cleanly without custom orchestration code.

---

## What a production version would add

- Real video input via OpenCV + RTSP stream
- YOLOv8 or a vision-language model on actual frames instead of sensor tags
- Redis pub/sub so alerts stream to a dashboard in real time
- ChromaDB for semantic memory across sessions
- Whisper for audio events (breaking glass, shouting)
- Docker container so it runs anywhere in one command
