# src/storage/event_store.py
import sys
sys.path.insert(0, "src")
import sqlite3
import json
import os
from contextlib import contextmanager
from models import FrameAnalysis, EventRecord

DB_PATH = os.getenv("DB_PATH", "outputs/events.db")


def init_db(db_path: str = DB_PATH):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                location_label TEXT,
                raw_description TEXT,
                objects_json TEXT,
                activity TEXT,
                security_concern_level TEXT,
                flags_json TEXT,
                alert_triggered INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # FTS5 virtual table for full-text search
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS frame_fts
            USING fts5(
                frame_id UNINDEXED,
                timestamp,
                location_label,
                raw_description,
                objects_text,
                activity
            )
        """)
        conn.commit()


@contextmanager
def get_db(db_path: str = DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def save_event(analysis: FrameAnalysis, alert_triggered: bool = False, db_path: str = DB_PATH) -> int:
    objects_json = json.dumps([obj.model_dump() for obj in analysis.objects])
    flags_json = json.dumps(analysis.flags)
    objects_text = " ".join(
        f"{obj.color or ''} {obj.detail or ''} {obj.type}" for obj in analysis.objects
    )

    with get_db(db_path) as conn:
        cursor = conn.execute("""
            INSERT INTO events
            (frame_id, timestamp, location_label, raw_description, objects_json,
             activity, security_concern_level, flags_json, alert_triggered)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            analysis.frame_id,
            analysis.timestamp,
            analysis.location_label,
            analysis.raw_description,
            objects_json,
            analysis.activity,
            analysis.security_concern_level,
            flags_json,
            1 if alert_triggered else 0,
        ))
        event_id = cursor.lastrowid

        conn.execute("""
            INSERT INTO frame_fts
            (frame_id, timestamp, location_label, raw_description, objects_text, activity)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            analysis.frame_id,
            analysis.timestamp,
            analysis.location_label,
            analysis.raw_description,
            objects_text,
            analysis.activity,
        ))

    return event_id


def get_all_events(db_path: str = DB_PATH) -> list[dict]:
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM events ORDER BY timestamp").fetchall()
        return [dict(row) for row in rows]
