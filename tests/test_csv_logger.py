"""Tests for CSV Logger"""

import csv
import tempfile
from pathlib import Path

from src.scheduler.utils.csv_logger import CSVLogger


class TestCSVLogger:
    """Test CSV Logger functionality"""

    def test_initialization(self):
        """Test CSV logger initializes with correct directory"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=True)

            assert logger.enabled is True
            assert logger.log_dir == Path(tmpdir)
            assert logger.log_path.exists()

    def test_disabled_logger(self):
        """Test disabled logger doesn't create files"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=False)

            assert logger.enabled is False
            # Should not create log files when disabled
            assert not (Path(tmpdir) / "smart_shelf_log.csv").exists()

    def test_log_state_transition(self):
        """Test logging state transitions to CSV"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=True)

            # Log a state transition
            logger.log_state_transition(
                event_type="ENTER_ENGAGED",
                old_state="STATE_A",
                new_state="STATE_B",
                distance_mm=450.5,
                debounce_elapsed_s=1.523,
            )

            # Read and verify CSV
            with open(logger.log_path, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 1
            assert rows[0]["event_type"] == "ENTER_ENGAGED"
            assert rows[0]["state"] == "STATE_B"
            assert rows[0]["distance_mm"] == "450.5"
            assert rows[0]["debounce_elapsed_s"] == "1.523"
            # AI fields should be empty for state-only log
            assert rows[0]["face_detected"] == ""
            assert rows[0]["body_detected"] == ""

    def test_log_state_with_ai_detection(self):
        """Test logging state transition with AI detection to CSV"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=True)

            # Mock AI analysis result
            ai_result = {
                "face_detected": True,
                "body_detected": True,
                "gaze_coordinates": {"x": 0.5, "y": 0.3},
                "distance_cm": 75.5,
                "engagement_score": 0.85,
                "confidence": 0.92,
            }

            # Log state transition with AI results
            logger.log_state_transition(
                event_type="ENGAGEMENT",
                old_state="STATE_A",
                new_state="STATE_B",
                distance_mm=450.5,
                debounce_elapsed_s=1.523,
                ai_result=ai_result,
            )

            # Read and verify CSV
            with open(logger.log_path, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 1
            assert rows[0]["event_type"] == "ENGAGEMENT"
            assert rows[0]["state"] == "STATE_B"
            assert rows[0]["distance_mm"] == "450.5"
            assert rows[0]["debounce_elapsed_s"] == "1.523"
            # AI fields should be populated
            assert rows[0]["face_detected"] == "True"
            assert rows[0]["body_detected"] == "True"
            assert rows[0]["gaze_x"] == "0.5"
            assert rows[0]["gaze_y"] == "0.3"
            assert rows[0]["distance_cm"] == "75.5"
            assert rows[0]["engagement_score"] == "0.85"
            assert rows[0]["confidence"] == "0.92"
            assert rows[0]["analysis_status"] == "SUCCESS"

    def test_log_ai_detection_backward_compat(self):
        """Test log_ai_detection method for backward compatibility"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=True)

            # Mock AI analysis result
            ai_result = {
                "face_detected": True,
                "body_detected": False,
                "gaze_coordinates": {"x": 0.7, "y": 0.4},
                "distance_cm": 80.0,
                "engagement_score": 0.75,
                "confidence": 0.88,
            }

            # Log using old method (for backward compatibility)
            logger.log_ai_detection(
                action_type="ENGAGEMENT", state="STATE_B", distance_mm=500.0, ai_result=ai_result
            )

            # Read and verify CSV
            with open(logger.log_path, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 1
            assert rows[0]["event_type"] == "ENGAGEMENT"
            assert rows[0]["state"] == "STATE_B"
            assert rows[0]["distance_mm"] == "500.0"
            assert rows[0]["face_detected"] == "True"
            assert rows[0]["body_detected"] == "False"

    def test_multiple_entries(self):
        """Test logging multiple entries to CSV"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=True)

            # Log multiple state transitions
            for i in range(3):
                logger.log_state_transition(
                    event_type=f"EVENT_{i}", old_state=f"STATE_{i}", new_state=f"STATE_{i + 1}"
                )

            # Read and verify
            with open(logger.log_path, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 3
            assert rows[0]["event_type"] == "EVENT_0"
            assert rows[1]["event_type"] == "EVENT_1"
            assert rows[2]["event_type"] == "EVENT_2"

    def test_disabled_logger_no_op(self):
        """Test disabled logger doesn't write any data"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = CSVLogger(log_directory=tmpdir, enabled=False)

            # Try to log data
            logger.log_state_transition(event_type="TEST", old_state="A", new_state="B")

            logger.log_ai_detection(action_type="TEST", ai_result={"face_detected": True})

            # Verify no files created
            csv_files = list(Path(tmpdir).glob("*.csv"))
            assert len(csv_files) == 0
