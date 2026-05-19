# src/storage/frame_index.py
import sys
sys.path.insert(0, "src")
import sqlite3
import json
import os
from storage.event_store import get_db, DB_PATH


def query_by_object(object_keyword: str, db_path: str = DB_PATH) -> list[dict]:
    """Find all frames containing a specific object type or color."""
    search = f"%{object_keyword.lower()}%"
    with get_db(db_path) as conn:
        rows = conn.execute("""
            SELECT * FROM events
            WHERE LOWER(objects_json) LIKE ?
               OR LOWER(activity) LIKE ?
            ORDER BY timestamp
        """, (search, search)).fetchall()
        return [dict(row) for row in rows]


def query_by_time_range(start: str, end: str, db_path: str = DB_PATH) -> list[dict]:
    """Find all frames within a time range. start/end in HH:MM format."""
    with get_db(db_path) as conn:
        # Handle midnight crossover: 23:00 to 01:00
        if start > end:
            rows = conn.execute("""
                SELECT * FROM events
                WHERE timestamp >= ? OR timestamp <= ?
                ORDER BY timestamp
            """, (start, end)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM events
                WHERE timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp
            """, (start, end)).fetchall()
        return [dict(row) for row in rows]


def query_by_location(location: str, db_path: str = DB_PATH) -> list[dict]:
    """Find all frames from a specific location."""
    with get_db(db_path) as conn:
        rows = conn.execute("""
            SELECT * FROM events
            WHERE LOWER(location_label) LIKE ?
            ORDER BY timestamp
        """, (f"%{location.lower()}%",)).fetchall()
        return [dict(row) for row in rows]


def query_natural(text: str, db_path: str = DB_PATH) -> list[dict]:
    """Search across all frame content using LIKE on all text columns."""
    search = f"%{text.lower()}%"
    with get_db(db_path) as conn:
        rows = conn.execute("""
            SELECT * FROM events
            WHERE LOWER(objects_json) LIKE ?
               OR LOWER(activity) LIKE ?
               OR LOWER(raw_description) LIKE ?
               OR LOWER(location_label) LIKE ?
               OR LOWER(flags_json) LIKE ?
            ORDER BY timestamp
        """, (search, search, search, search, search)).fetchall()
        return [dict(row) for row in rows]


def format_results(rows: list[dict]) -> str:
    """Format query results as readable string for agent tool output."""
    if not rows:
        return "No matching events found."
    lines = []
    for row in rows:
        objects = json.loads(row.get("objects_json", "[]"))
        obj_str = ", ".join(f"{o.get('color','')} {o.get('type','')}".strip() for o in objects) or "no objects"
        lines.append(
            f"Frame {row['frame_id']} | {row['timestamp']} | {row['location_label']} | {obj_str} | {row['activity']}"
        )
    return "\n".join(lines)
