# tests/test_storage.py
import sys, os, gc, time
sys.path.insert(0, "src")
os.environ["DB_PATH"] = "outputs/test_events.db"

import json
import pytest
from storage.event_store import init_db, save_event, get_all_events, DB_PATH
from storage.frame_index import query_by_object, query_by_location, query_natural


TEST_DB = "outputs/test_events.db"


def _safe_remove(path: str, retries: int = 5, delay: float = 0.2):
    """Remove a file with retries to handle Windows file locking."""
    gc.collect()  # Force Python to release any SQLite connections
    for i in range(retries):
        try:
            if os.path.exists(path):
                os.remove(path)
            return
        except PermissionError:
            if i < retries - 1:
                time.sleep(delay)
            else:
                pass  # Give up gracefully — next test will retry


@pytest.fixture(autouse=True)
def fresh_db():
    os.makedirs("outputs", exist_ok=True)
    _safe_remove(TEST_DB)
    init_db(TEST_DB)
    yield
    _safe_remove(TEST_DB)


def test_save_and_retrieve_event(blue_truck_analysis):
    event_id = save_event(blue_truck_analysis, db_path=TEST_DB)
    assert event_id is not None
    events = get_all_events(TEST_DB)
    assert len(events) == 1
    assert events[0]["frame_id"] == 1

def test_query_by_location(blue_truck_analysis):
    save_event(blue_truck_analysis, db_path=TEST_DB)
    results = query_by_location("garage", TEST_DB)
    assert len(results) >= 1

def test_query_returns_empty_for_no_match(blue_truck_analysis):
    save_event(blue_truck_analysis, db_path=TEST_DB)
    results = query_by_location("nonexistent location xyz", TEST_DB)
    assert len(results) == 0
