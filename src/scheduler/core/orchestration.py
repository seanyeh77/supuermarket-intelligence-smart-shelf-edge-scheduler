"""Orchestration Service - Coordinates polling, state machine, and actions

This service:
- Polls Edge sensors at 1Hz
- Feeds readings to State Machine
- Triggers actions based on state transitions
- Manages stock check cron job
"""

import asyncio
import logging
from enum import Enum
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.scheduler.config import Settings
from src.scheduler.core.ai_client import AIClient
from src.scheduler.core.polling_service import EdgeClient
from src.scheduler.core.state_machine import ShelfState, StateMachine, StateTransitionEvent
from src.scheduler.utils.csv_logger import CSVLogger

logger = logging.getLogger(__name__)


class ActionType(str, Enum):
    """Types of actions that can be triggered"""

    ENGAGEMENT = "ENGAGEMENT"  # A->B transition
    STOCK_CHECK = "STOCK_CHECK"  # Cron job
    RELEASE = "RELEASE"  # B->A transition (log only)


class OrchestrationService:
    """
    Orchestrates the entire Smart Shelf system.

    Responsibilities:
    - Poll Edge sensors at configured interval (1Hz)
    - Maintain State Machine with sensor data
    - Trigger actions on state transitions
    - Run periodic stock checks
    """

    def __init__(self, settings: Settings):
        """
        Initialize Orchestration Service.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.polling_interval = settings.polling_interval_seconds

        # Core components
        self.state_machine = StateMachine(settings=settings)
        self.edge_client = EdgeClient(settings=settings)
        self.ai_client = AIClient(settings=settings)

        # CSV Logger for event recording
        self.csv_logger = CSVLogger(
            log_directory=settings.csv_log_directory, enabled=settings.csv_logging_enabled
        )

        # Scheduler for stock checks
        self.scheduler = AsyncIOScheduler()

        # State tracking
        self._polling_task: asyncio.Task | None = None
        self._is_running = False

    async def initialize(self):
        """
        Initialize the orchestration service.

        - Check Edge health
        - Push initial config to Edge
        - Calculate reference distance from background readings
        - Start scheduler
        """
        logger.info("Initializing Orchestration Service...")

        if not self.settings.skip_health_checks:
            # Check Edge health
            health = await self.edge_client.health_check()
            logger.info(f"Edge health check: {health['status']}")

            # Push config to Edge
            config_result = await self.edge_client.push_config(
                read_interval=self.settings.edge_read_interval,
                max_history=self.settings.edge_max_history,
            )
            logger.info(f"Config pushed to Edge: {config_result}")
        else:
            logger.warning("Skipping health checks (SKIP_HEALTH_CHECKS=true)")

        # Initialize reference distance from background readings
        await self._initialize_reference_distance()

        # Setup stock check cron job
        self.scheduler.add_job(
            self._handle_stock_check_action,
            "interval",
            minutes=self.settings.stock_check_interval_minutes,
            id="stock_check",
        )

        logger.info("Orchestration Service initialized")

    async def start(self):
        """Start the orchestration service (polling loop + scheduler)"""
        if self._is_running:
            logger.warning("Orchestration Service already running")
            return

        logger.info("Starting Orchestration Service...")
        self._is_running = True

        # Start scheduler
        self.scheduler.start()

        # Start polling loop
        self._polling_task = asyncio.create_task(self._polling_loop())

        logger.info("Orchestration Service started")

    async def stop(self):
        """Stop the orchestration service"""
        if not self._is_running:
            return

        logger.info("Stopping Orchestration Service...")
        self._is_running = False

        # Stop scheduler
        self.scheduler.shutdown()

        # Cancel polling task
        if self._polling_task:
            self._polling_task.cancel()
            try:
                await self._polling_task
            except asyncio.CancelledError:
                pass

        logger.info("Orchestration Service stopped")

    async def shutdown(self):
        """Shutdown and cleanup resources"""
        logger.info("Shutting down Orchestration Service...")

        await self.stop()

        # Close clients
        await self.edge_client.close()
        await self.ai_client.close()

        logger.info("Orchestration Service shutdown complete")

    async def _initialize_reference_distance(self):
        """
        Initialize reference distance (Ref_Dist) from background readings.

        On startup:
        1. Fetch distance history from Edge (前 10 秒的背景數據)
        2. Calculate average as reference distance (100% = no person)
        3. Store in state machine for subsequent state logic

        If unable to get readings, falls back to configured default value.
        """
        logger.info("Initializing reference distance from background readings (前 10 秒)...")

        try:
            # Get 10 seconds of distance history from Edge
            history = await self.edge_client.get_distance_history(
                time_range_ms=10000  # 10 seconds
            )
            readings = history.get("readings", [])

            if readings:
                # Extract distance values
                distances = [r["distance_mm"] for r in readings if "distance_mm" in r]

                if distances:
                    # Calculate reference distance as average of all background readings
                    ref_dist = sum(distances) / len(distances)

                    # Update state machine with calculated reference distance
                    self.state_machine.reference_distance = ref_dist

                    logger.info(
                        f"Reference distance calculated from {len(distances)} readings (10s): "
                        f"{ref_dist:.2f}mm (min: {min(distances):.2f}mm,"
                        f" max: {max(distances):.2f}mm)"
                    )
                    return

            # No readings - log warning and use default
            logger.warning(
                f"No background readings available. "
                f"Using configured default: {self.settings.reference_distance_mm}mm"
            )

        except Exception as e:
            logger.error(f"Failed to initialize reference distance: {e}")
            logger.warning(f"Using configured default: {self.settings.reference_distance_mm}mm")

        # Fallback: use configured default value
        self.state_machine.reference_distance = self.settings.reference_distance_mm

    async def _polling_loop(self):
        """
        Main polling loop - runs at configured interval (5s).

        - Poll Edge for 5 seconds of sensor data
        - Analyze batch to determine state
        - Execute actions if needed (camera + AI)
        - Log everything in one entry
        """
        logger.info(f"Starting polling loop (interval: {self.polling_interval}s)")

        while self._is_running:
            try:
                # Poll Edge sensors (get 5 seconds of data)
                readings = await self._poll_edge_sensors()

                if readings:
                    # Process batch of readings and determine state
                    await self._process_batch_and_log(readings)

                # Wait for next poll interval (5 seconds)
                await asyncio.sleep(self.polling_interval)

            except asyncio.CancelledError:
                logger.info("Polling loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in polling loop: {e}", exc_info=True)
                await asyncio.sleep(self.polling_interval)

    async def _poll_edge_sensors(self) -> list[dict[str, Any]]:
        """
        Poll Edge service for distance sensor history.

        Returns:
            List of sensor readings
        """
        try:
            history = await self.edge_client.get_distance_history()
            return history.get("readings", [])
        except Exception as e:
            logger.error(f"Failed to poll Edge sensors: {e}")
            return []

    async def _process_batch_and_log(self, readings: list[dict[str, Any]]):
        """
        Process a batch of readings (5 seconds worth), determine state,
        execute actions if needed, and log everything in one entry.

        Args:
            readings: List of sensor readings from the past 5 seconds
        """
        if not readings:
            return

        # Feed all readings to state machine to update state
        last_event = None
        for reading in readings:
            event = self.state_machine.process_reading(reading)
            if event:
                last_event = event

        # Get current state after processing all readings
        current_state = self.state_machine.current_state
        last_reading = self.state_machine._last_reading

        # Prepare log data
        distance_mm = last_reading["distance_mm"] if last_reading else None
        debounce_elapsed = self.state_machine._last_debounce_elapsed

        # Initialize AI analysis results (will be populated if action taken)
        ai_result = None
        event_type = None

        # Execute action based on state transition event (not current state)
        if last_event == StateTransitionEvent.ENTER_ENGAGED:
            # A → B transition: trigger customer analysis
            event_type = last_event.value  # "ENTER_ENGAGED"
            ai_result = await self._execute_engagement_action()
        elif last_event == StateTransitionEvent.RELEASE:
            # B → A transition: just log the release
            event_type = last_event.value  # "RELEASE"
        else:
            # No transition, just record current state
            event_type = current_state.value  # "EMPTY"/"ENGAGED"/"BUFFER"

        # Log the complete entry with state and AI results in one row
        self.csv_logger.log_state_transition(
            event_type=event_type,
            old_state=current_state.value,
            new_state=current_state.value,
            distance_mm=distance_mm,
            debounce_elapsed_s=debounce_elapsed,
            ai_result=ai_result,  # Include AI results in the same log entry
        )

    async def _execute_engagement_action(self) -> dict[str, Any] | None:
        """
        Execute engagement action: capture camera and analyze with AI.

        Returns:
            AI analysis result or None if failed
        """
        try:
            # Capture camera image
            camera_result = await self.edge_client.capture_camera()
            image_base64 = camera_result.get("image")

            if not image_base64:
                logger.error("No image data from camera")
                return None

            # Analyze with AI
            ai_result = await self.ai_client.analyze_for_engagement(image_base64)

            logger.info(f"Engagement analysis: {ai_result}")
            return ai_result

        except Exception as e:
            logger.error(f"Failed to execute engagement action: {e}", exc_info=True)
            return None

    async def _handle_state_event(self, event: StateTransitionEvent) -> dict[str, Any] | None:
        """
        Handle state machine transition events.

        Args:
            event: State transition event

        Returns:
            Action result dict
        """
        logger.info(f"State transition event: {event}")

        # Log state transition to CSV
        current_state = self.state_machine.current_state
        old_state = current_state.name if hasattr(current_state, "name") else str(current_state)

        # Get latest distance reading and debounce elapsed time
        last_reading = self.state_machine._last_reading
        distance_mm = last_reading["distance_mm"] if last_reading else None
        debounce_elapsed = self.state_machine._last_debounce_elapsed

        if event == StateTransitionEvent.ENTER_ENGAGED:
            new_state = "STATE_B"

            self.csv_logger.log_state_transition(
                event_type=event.value,
                old_state=old_state,
                new_state=new_state,
                distance_mm=distance_mm,
                debounce_elapsed_s=debounce_elapsed,
            )
            return await self._handle_engagement_action()
        elif event == StateTransitionEvent.RELEASE:
            new_state = "STATE_A"

            self.csv_logger.log_state_transition(
                event_type=event.value,
                old_state=old_state,
                new_state=new_state,
                distance_mm=distance_mm,
                debounce_elapsed_s=debounce_elapsed,
            )
            return await self._handle_release_action()

        return None

    async def _handle_engagement_action(self) -> dict[str, Any]:
        """
        Handle engagement action (A->B transition).

        - Trigger Edge camera capture
        - Send Base64 image to AI for full analysis

        Returns:
            Action result with camera data and AI analysis
        """
        logger.info("Executing ENGAGEMENT action (A->B transition)")

        try:
            # Capture camera image
            camera_data = await self.edge_client.capture_camera()
            logger.info(f"Camera captured: {camera_data['width']}x{camera_data['height']}")

            # Analyze with AI (full detection for engagement)
            ai_analysis = await self.ai_client.analyze_for_engagement(
                image_base64=camera_data["image"]
            )
            logger.info(f"AI analysis: {ai_analysis}")

            # Log AI detection to CSV
            self.csv_logger.log_ai_detection(
                action_type=ActionType.ENGAGEMENT, ai_result=ai_analysis
            )

            return {
                "action": ActionType.ENGAGEMENT,
                "timestamp": camera_data["timestamp"],
                "camera_data": camera_data,
                "ai_analysis": ai_analysis,
            }

        except Exception as e:
            logger.error(f"Engagement action failed: {e}", exc_info=True)

            # Log error to CSV
            self.csv_logger.log_ai_detection(action_type=ActionType.ENGAGEMENT, error=str(e))

            return {
                "action": ActionType.ENGAGEMENT,
                "error": str(e),
            }

    async def _handle_release_action(self) -> dict[str, Any]:
        """
        Handle release action (B->A transition).

        Currently just logs the event (no camera/AI needed).

        Returns:
            Action result
        """
        logger.info("Customer released (B->A transition)")

        return {
            "action": ActionType.RELEASE,
            "logged": True,
        }

    async def _handle_stock_check_action(self) -> dict[str, Any]:
        """
        Handle stock check action (cron job).

        Only runs if current state is A (Empty).
        - Trigger Edge camera capture
        - Send Base64 image to AI for stock analysis

        Returns:
            Action result with camera data and AI analysis
        """
        logger.info("Executing STOCK_CHECK action (cron)")

        # Only run if shelf is empty (State A)
        if self.state_machine.current_state != ShelfState.STATE_A:
            logger.info(
                f"Skipping stock check - not in State A (current: "
                f"{self.state_machine.current_state})"
            )
            return {
                "action": ActionType.STOCK_CHECK,
                "skipped": True,
                "reason": f"Current state: {self.state_machine.current_state}",
            }

        try:
            # Capture camera image
            camera_data = await self.edge_client.capture_camera()
            logger.info(
                f"Stock check camera captured:{camera_data['width']}x{camera_data['height']}"
            )

            # Analyze with AI (stock check profile)
            ai_analysis = await self.ai_client.analyze_for_stock_check(
                image_base64=camera_data["image"]
            )
            logger.info(f"Stock check AI analysis: {ai_analysis}")

            # Log stock check to CSV
            self.csv_logger.log_ai_detection(
                action_type=ActionType.STOCK_CHECK, ai_result=ai_analysis
            )

            return {
                "action": ActionType.STOCK_CHECK,
                "timestamp": camera_data["timestamp"],
                "camera_data": camera_data,
                "ai_analysis": ai_analysis,
            }

        except Exception as e:
            logger.error(f"Stock check action failed: {e}", exc_info=True)

            # Log error to CSV
            self.csv_logger.log_ai_detection(action_type=ActionType.STOCK_CHECK, error=str(e))

            return {
                "action": ActionType.STOCK_CHECK,
                "error": str(e),
            }

    def get_status(self) -> dict[str, Any]:
        """Get current orchestration status"""
        return {
            "is_running": self._is_running,
            "polling_interval": self.polling_interval,
            "state_machine": self.state_machine.get_state_info(),
            "scheduler_running": self.scheduler.running,
        }
