"""CSV Logger for state transitions and AI detection results"""

import csv
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class CSVLogger:
    """CSV Logger for recording events to a single CSV file"""

    def __init__(self, log_directory: str, enabled: bool = True):
        """
        Initialize CSV Logger.

        Args:
            log_directory: Directory to store CSV log file
            enabled: Whether CSV logging is enabled
        """
        self.enabled = enabled
        self.log_dir = Path(log_directory)

        if self.enabled:
            # Create log directory if it doesn't exist
            self.log_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"CSV logging enabled: {self.log_dir}")

            # Initialize single log file
            self._init_log()

    def _init_log(self):
        """Initialize log file with headers"""
        self.log_path = self.log_dir / "smart_shelf_log.csv"

        # Create file with headers if it doesn't exist
        if not self.log_path.exists():
            with open(self.log_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        "timestamp",
                        "event_type",
                        "state",
                        "distance_mm",
                        "debounce_elapsed_s",
                        "face_detected",
                        "body_detected",
                        "gaze_x",
                        "gaze_y",
                        "distance_cm",
                        "engagement_score",
                        "confidence",
                        "analysis_status",
                    ]
                )
            logger.info(f"Created log file: {self.log_path}")

    def log_state_transition(
        self,
        event_type: str,
        old_state: str,
        new_state: str,
        distance_mm: float | None = None,
        debounce_elapsed_s: float | None = None,
        ai_result: dict[str, Any] | None = None,
    ):
        """
        Log state transition event with optional AI analysis to CSV.

        Args:
            event_type: Type of transition event (e.g., 'ENTER_ENGAGED', 'RELEASE', 'STATE_A')
            old_state: Previous state (e.g., 'STATE_A', 'STATE_B')
            new_state: New state after transition
            distance_mm: Distance reading in mm
            debounce_elapsed_s: Debounce timer elapsed time in seconds
            ai_result: Optional AI analysis result dictionary
        """
        if not self.enabled:
            return

        try:
            timestamp = datetime.now().isoformat()

            # Extract AI analysis values if available
            if ai_result:
                face_detected = ai_result.get("face_detected", False)
                body_detected = ai_result.get("body_detected", False)
                gaze = ai_result.get("gaze_coordinates", {})
                gaze_x = gaze.get("x") if gaze else None
                gaze_y = gaze.get("y") if gaze else None
                distance_cm = ai_result.get("distance_cm")
                engagement_score = ai_result.get("engagement_score")
                confidence = ai_result.get("confidence")
                status = "SUCCESS"
            else:
                face_detected = None
                body_detected = None
                gaze_x = None
                gaze_y = None
                distance_cm = None
                engagement_score = None
                confidence = None
                status = None

            with open(self.log_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        timestamp,
                        event_type,
                        new_state,
                        round(distance_mm, 2) if distance_mm is not None else "",
                        round(debounce_elapsed_s, 3) if debounce_elapsed_s is not None else "",
                        face_detected if face_detected is not None else "",
                        body_detected if body_detected is not None else "",
                        round(gaze_x, 3) if gaze_x is not None else "",
                        round(gaze_y, 3) if gaze_y is not None else "",
                        round(distance_cm, 2) if distance_cm is not None else "",
                        round(engagement_score, 3) if engagement_score is not None else "",
                        round(confidence, 3) if confidence is not None else "",
                        status if status else "",
                    ]
                )

            logger.debug(f"Logged: {event_type} - {new_state}")

        except Exception as e:
            logger.error(f"Failed to log to CSV: {e}")

    def log_ai_detection(
        self,
        action_type: str,
        state: str = "",
        distance_mm: float | None = None,
        ai_result: dict[str, Any] | None = None,
        error: str | None = None,
    ):
        """
        Deprecated: Use log_state_transition with ai_result parameter instead.
        This method is kept for backward compatibility.
        """
        # For backward compatibility, create a simple log entry
        self.log_state_transition(
            event_type=action_type,
            old_state=state,
            new_state=state,
            distance_mm=distance_mm,
            ai_result=ai_result,
        )

    def close(self):
        """Close CSV logger and cleanup resources"""
        if self.enabled:
            logger.info("CSV logger closed")
