# tests/test_simulator.py
from simulator.telemetry_simulator import get_telemetry_stream
from simulator.video_simulator import get_video_stream


def test_frame_count():
    frames = list(get_video_stream())
    assert len(frames) == 25

def test_telemetry_count():
    telem = list(get_telemetry_stream())
    assert len(telem) == 25

def test_frame_ids_match():
    for v, t in zip(get_video_stream(), get_telemetry_stream()):
        assert v.frame_id == t.frame_id

def test_video_frame_has_description():
    for frame in get_video_stream():
        assert isinstance(frame.description, str)
        assert len(frame.description) > 0

def test_telemetry_location_labels():
    valid = {"main gate", "garage", "parking lot", "side entrance", "perimeter"}
    for t in get_telemetry_stream():
        assert t.location_label in valid
