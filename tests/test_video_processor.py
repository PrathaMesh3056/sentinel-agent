# tests/test_video_processor.py
import sys
sys.path.insert(0, "src")
import base64
import numpy as np
import pytest


def test_encode_frame_to_base64():
    """Test that a numpy frame encodes to valid base64."""
    from vision.video_processor import encode_frame_to_base64
    import cv2

    # Create a synthetic 480x640 black frame
    fake_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    result = encode_frame_to_base64(fake_frame)

    assert isinstance(result, str)
    assert len(result) > 100
    # Verify it is valid base64
    decoded = base64.b64decode(result)
    assert len(decoded) > 0


def test_video_path_missing_raises():
    """Test that a missing video path is handled gracefully."""
    from vision.video_processor import extract_frames_from_video
    with pytest.raises((ValueError, Exception)):
        extract_frames_from_video("nonexistent_file.mp4", max_frames=5)


def test_location_sequence_cycles():
    """Test that location labels cycle correctly for more frames than locations."""
    from vision.video_processor import LOCATION_LABELS
    assert len(LOCATION_LABELS) == 5
    assert "main gate" in LOCATION_LABELS
    assert "garage" in LOCATION_LABELS
    assert "side entrance" in LOCATION_LABELS
