"""
Demo script to show CSV logging functionality
"""

import tempfile
from pathlib import Path

from src.scheduler.utils.csv_logger import CSVLogger

# Create a temporary directory for demo
with tempfile.TemporaryDirectory() as tmpdir:
    print(f"Demo log directory: {tmpdir}")

    # Initialize CSV logger
    logger = CSVLogger(log_directory=tmpdir, enabled=True)

    # Log a state transition without AI result (e.g., STATE_A monitoring)
    logger.log_state_transition(
        event_type="STATE_A",
        old_state="STATE_A",
        new_state="STATE_A",
        distance_mm=2950.5,
        debounce_elapsed_s=0.0,
    )

    # Log an engagement event with AI analysis
    ai_result = {
        "face_detected": True,
        "body_detected": True,
        "gaze_coordinates": {"x": 0.45, "y": 0.32},
        "distance_cm": 75.5,
        "engagement_score": 0.85,
        "confidence": 0.92,
    }

    logger.log_state_transition(
        event_type="ENGAGEMENT",
        old_state="STATE_A",
        new_state="STATE_B",
        distance_mm=1450.3,
        debounce_elapsed_s=1.523,
        ai_result=ai_result,
    )

    # Log a release event
    logger.log_state_transition(
        event_type="RELEASE",
        old_state="STATE_B",
        new_state="STATE_A",
        distance_mm=2850.7,
        debounce_elapsed_s=3.015,
    )

    # Read and display the CSV file
    log_file = Path(tmpdir) / "smart_shelf_log.csv"
    print(f"\n{'=' * 80}")
    print(f"CSV Log Contents ({log_file.name}):")
    print(f"{'=' * 80}\n")

    with open(log_file, encoding="utf-8") as f:
        print(f.read())

    print(f"{'=' * 80}")
    print("✅ CSV logging is working correctly!")
    print(f"{'=' * 80}")
