"""
Smart Shelf Edge Scheduler — Example Entry Point

Demonstrates how to:
1. Load application settings (Settings)
2. Use the StateMachine to process distance sensor readings
3. Record state transitions via CSVLogger
4. Start the FastAPI server
"""

import logging
import time

import uvicorn

from src.scheduler.config import settings
from src.scheduler.core.state_machine import ShelfState, StateMachine, StateTransitionEvent
from src.scheduler.utils.csv_logger import CSVLogger

logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Example 1: State Machine simulation
# ---------------------------------------------------------------------------


def demo_state_machine() -> None:
    """Simulate a series of sensor readings and observe state machine transitions."""

    print("\n" + "=" * 60)
    print("Example 1: StateMachine Simulation")
    print("=" * 60)

    sm = StateMachine(settings=settings)
    csv_logger = CSVLogger(log_directory=settings.csv_log_directory, enabled=True)

    # Simulated reading sequence: (distance_mm, description)
    readings = [
        (2950.0, "Shelf empty — distance near reference value"),
        (2800.0, "Still in State A range"),
        (1200.0, "Customer approaching — below 50% threshold, debounce starts"),
        (1100.0, "Customer continues to approach"),
        (1050.0, "Still approaching (debounce requires 1.5s)"),
        (2900.0, "Customer leaving — distance recovering, release debounce starts"),
        (3000.0, "Fully released"),
    ]

    base_time = time.time()

    for i, (distance_mm, description) in enumerate(readings):
        # Simulate a 2-second gap at reading 3 so the debounce timer fires (> 1.5s)
        if i == 3:
            base_time -= 2.0  # push debounce elapsed past 1.5s

        reading = {
            "distance_mm": distance_mm,
            "timestamp": base_time + i * 0.5,
        }

        old_state: ShelfState = sm.current_state
        event: StateTransitionEvent | None = sm.process_reading(reading)
        new_state: ShelfState = sm.current_state

        print(f"  [{i + 1}] {description}")
        print(
            f"       distance={distance_mm:.1f}mm  state={old_state.value} -> {new_state.value}"
            f"  event={event}"
        )

        # Log every reading to CSV
        csv_logger.log_state_transition(
            event_type=event.value if event else new_state.value,
            old_state=old_state.value,
            new_state=new_state.value,
            distance_mm=distance_mm,
            debounce_elapsed_s=sm._last_debounce_elapsed or 0.0,
        )

    print(f"\n  CSV log written to: {settings.csv_log_directory}/smart_shelf_log.csv")


# ---------------------------------------------------------------------------
# Example 2: ENGAGEMENT event with AI analysis result
# ---------------------------------------------------------------------------


def demo_engagement_with_ai() -> None:
    """Demonstrate recording an A->B ENGAGEMENT event with an AI analysis payload."""

    print("\n" + "=" * 60)
    print("Example 2: ENGAGEMENT Event with AI Result")
    print("=" * 60)

    csv_logger = CSVLogger(log_directory=settings.csv_log_directory, enabled=True)

    ai_result = {
        "face_detected": True,
        "body_detected": True,
        "gaze_coordinates": {"x": 0.45, "y": 0.32},
        "distance_cm": 75.5,
        "engagement_score": 0.85,
        "confidence": 0.92,
    }

    csv_logger.log_state_transition(
        event_type="ENGAGEMENT",
        old_state=ShelfState.STATE_A.value,
        new_state=ShelfState.STATE_B.value,
        distance_mm=1200.0,
        debounce_elapsed_s=1.52,
        ai_result=ai_result,
    )

    print("  ENGAGEMENT event (with AI result) recorded.")
    print(
        f"  engagement_score={ai_result['engagement_score']}, confidence={ai_result['confidence']}"
    )


# ---------------------------------------------------------------------------
# Example 3: Start the FastAPI server
# ---------------------------------------------------------------------------


def run_server() -> None:
    """Start the full FastAPI server with sensor polling and the scheduler."""

    print("\n" + "=" * 60)
    print("Example 3: Start FastAPI Server")
    print(f"  Visit http://{settings.host}:{settings.port}/docs for API documentation")
    print("=" * 60)

    uvicorn.run(
        "src.scheduler.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        log_level=settings.log_level,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(mode: str = "demo") -> None:
    """Main entry point.

    Args:
        mode: ``"demo"`` runs the offline examples;
              ``"server"`` starts the FastAPI server.
    """
    if mode == "server":
        run_server()
    else:
        # Run offline demos (no Edge or AI service required)
        demo_state_machine()
        demo_engagement_with_ai()
        print("\n✅ All examples completed.")


if __name__ == "__main__":
    import sys

    main(mode=sys.argv[1] if len(sys.argv) > 1 else "demo")
