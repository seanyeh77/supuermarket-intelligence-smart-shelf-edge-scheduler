"""Pytest configuration and shared fixtures"""

from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def mock_settings():
    """Mock settings for testing"""
    from src.scheduler.config import Settings

    return Settings(
        environment="development",
        edge_base_url="http://test-edge:8001",
        ai_base_url="http://test-ai:8080",
        reference_distance_mm=3000.0,
        state_a_threshold=0.90,
        state_b_threshold=0.50,
        state_b_debounce_seconds=1.5,
        release_threshold=0.90,
        release_debounce_seconds=3.0,
        polling_interval_seconds=5.0,
        polling_time_range_ms=5000,
        stock_check_interval_minutes=5,
    )


@pytest.fixture
def sample_distance_readings():
    """Sample distance sensor readings"""
    import time

    base_time = time.time()
    return [
        {"distance_mm": 950.0, "timestamp": base_time, "sensor": "distance", "unit": "mm"},
        {"distance_mm": 920.0, "timestamp": base_time + 0.1, "sensor": "distance", "unit": "mm"},
        {"distance_mm": 900.0, "timestamp": base_time + 0.2, "sensor": "distance", "unit": "mm"},
        {"distance_mm": 450.0, "timestamp": base_time + 0.3, "sensor": "distance", "unit": "mm"},
        {"distance_mm": 430.0, "timestamp": base_time + 0.4, "sensor": "distance", "unit": "mm"},
    ]


@pytest.fixture
def mock_httpx_client():
    """Mock httpx AsyncClient for testing"""
    mock_client = AsyncMock()
    return mock_client


@pytest.fixture
def mock_edge_health_response():
    """Mock Edge health check response"""
    import time

    return {
        "status": "OK",
        "timestamp": time.time(),
        "version": "2.0.0",
        "sensor_mode": "virtual",
    }


@pytest.fixture
def mock_edge_history_response(sample_distance_readings):
    """Mock Edge sensor history response"""
    return {
        "sensor_name": "distance",
        "count": len(sample_distance_readings),
        "readings": sample_distance_readings,
    }


@pytest.fixture
def mock_camera_capture_response():
    """Mock Edge camera capture response"""
    import time

    # Small base64 test image (1x1 red pixel JPEG)
    test_image_base64 = (
        "/9j/4AAQSkZJRgABAQEAYABgAAD/"
        "2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
        "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBD"
        "AQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIy"
        "MjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAB"
        "AAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAv/"
        "xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAA"
        "AAAAAAAAAAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMB"
        "AAIRAxEAPwCqAA//2Q=="
    )

    return {
        "image": test_image_base64,
        "width": 640,
        "height": 480,
        "timestamp": time.time(),
        "frame_count": 1,
        "format": "jpeg",
    }


@pytest.fixture
def mock_ai_analyze_response():
    """Mock AI server analyze response"""
    return {
        "face_detected": True,
        "body_detected": True,
        "gaze_x": 0.45,
        "gaze_y": 0.52,
        "distance_mm": 650.5,
    }
