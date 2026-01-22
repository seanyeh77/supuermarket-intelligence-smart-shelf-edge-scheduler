"""State Machine for Smart Shelf Detection Logic

Implements the A/B/C state machine:
- State A (Empty): Distance >= Reference * 90%
- State B (Engaged): Distance < Reference * 50% for 1.5s
- State C (Buffer): Between 50% and 90%
- Release: Return to State A if > 90% for 3.0s from State B
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ShelfState(str, Enum):
    """Shelf occupancy states"""

    STATE_A = "EMPTY"  # Distance >= 90% of reference
    STATE_B = "ENGAGED"  # Distance < 50% of reference (with debounce)
    STATE_C = "BUFFER"  # Between 50% and 90%


class StateTransitionEvent(str, Enum):
    """State transition events that trigger actions"""

    ENTER_ENGAGED = "ENTER_ENGAGED"  # A -> B transition (trigger camera + AI)
    RELEASE = "RELEASE"  # B -> A transition


@dataclass
class StateMachine:
    """State Machine for shelf detection logic with debouncing"""

    settings: Any  # Settings object with configuration

    # State tracking
    current_state: ShelfState = ShelfState.STATE_A

    # Debouncing timers
    _engage_timer_start: float | None = None
    _release_timer_start: float | None = None

    # Last transition debounce elapsed time (for logging)
    _last_debounce_elapsed: float | None = None

    # Last reading (for logging)
    _last_reading: dict[str, Any] | None = None

    # Configuration (populated from settings)
    reference_distance: float = field(init=False)
    state_a_threshold: float = field(init=False)
    state_b_threshold: float = field(init=False)
    state_b_debounce_seconds: float = field(init=False)
    release_threshold: float = field(init=False)
    release_debounce_seconds: float = field(init=False)

    def __post_init__(self):
        """Initialize configuration from settings"""
        self.reference_distance = self.settings.reference_distance_mm
        self.state_a_threshold = self.settings.state_a_threshold
        self.state_b_threshold = self.settings.state_b_threshold
        self.state_b_debounce_seconds = self.settings.state_b_debounce_seconds
        self.release_threshold = self.settings.release_threshold
        self.release_debounce_seconds = self.settings.release_debounce_seconds

    def process_reading(self, reading: dict[str, Any]) -> StateTransitionEvent | None:
        """
        Process a distance sensor reading and update state machine.

        Args:
            reading: Dict with keys: distance_mm, timestamp

        Returns:
            StateTransitionEvent if a significant transition occurs, None otherwise
        """
        distance_mm = reading["distance_mm"]
        timestamp = reading["timestamp"]

        # Store last reading for logging purposes
        self._last_reading = reading

        # Calculate distance ratio
        distance_ratio = distance_mm / self.reference_distance

        # Process state transitions
        event = self._process_state_logic(distance_ratio, timestamp)

        return event

    def _process_state_logic(
        self, distance_ratio: float, timestamp: float
    ) -> StateTransitionEvent | None:
        """
        Process state machine logic based on distance ratio.

        Returns:
            StateTransitionEvent if a transition occurs, None otherwise
        """
        current = self.current_state

        if current == ShelfState.STATE_A:
            return self._process_state_a(distance_ratio, timestamp)
        elif current == ShelfState.STATE_B:
            return self._process_state_b(distance_ratio, timestamp)
        elif current == ShelfState.STATE_C:
            return self._process_state_c(distance_ratio, timestamp)

        return None

    def _process_state_a(
        self, distance_ratio: float, timestamp: float
    ) -> StateTransitionEvent | None:
        """Process State A (Empty) logic"""
        # If distance drops below 90%, move to State C (Buffer)
        if distance_ratio < self.state_a_threshold:
            self.current_state = ShelfState.STATE_C
            self._engage_timer_start = None  # Reset engage timer
            # Immediately process State C logic on same reading
            return self._process_state_c(distance_ratio, timestamp)

        return None

    def _process_state_b(
        self, distance_ratio: float, timestamp: float
    ) -> StateTransitionEvent | None:
        """Process State B (Engaged) logic with release debouncing"""
        # Check for release condition (distance > 90%)
        if distance_ratio > self.release_threshold:
            # Start or continue release timer
            if self._release_timer_start is None:
                self._release_timer_start = timestamp

            # Check if held for required duration
            elapsed = timestamp - self._release_timer_start
            if elapsed >= self.release_debounce_seconds:
                # Release! Record debounce elapsed time before resetting
                self._last_debounce_elapsed = elapsed
                self.current_state = ShelfState.STATE_A
                self._release_timer_start = None
                self._engage_timer_start = None
                return StateTransitionEvent.RELEASE
        else:
            # Distance dropped back down, reset release timer
            self._release_timer_start = None
            self._last_debounce_elapsed = None

        return None

    def _process_state_c(
        self, distance_ratio: float, timestamp: float
    ) -> StateTransitionEvent | None:
        """Process State C (Buffer) logic with engage debouncing"""
        # Check for return to State A (distance > 90%)
        if distance_ratio >= self.state_a_threshold:
            self.current_state = ShelfState.STATE_A
            self._engage_timer_start = None
            self._release_timer_start = None
            self._last_debounce_elapsed = None
            return None

        # Check for engage condition (distance < 50%)
        if distance_ratio < self.state_b_threshold:
            # Start or continue engage timer
            if self._engage_timer_start is None:
                self._engage_timer_start = timestamp

            # Check if held for required duration
            elapsed = timestamp - self._engage_timer_start
            if elapsed >= self.state_b_debounce_seconds:
                # Engage! Record debounce elapsed time before resetting
                self._last_debounce_elapsed = elapsed
                self.current_state = ShelfState.STATE_B
                self._engage_timer_start = None
                return StateTransitionEvent.ENTER_ENGAGED
        else:
            # Distance rose back up, reset engage timer
            self._engage_timer_start = None
            self._last_debounce_elapsed = None

        return None

    def get_state_info(self) -> dict[str, Any]:
        """Get current state machine information"""
        return {
            "current_state": self.current_state.value,
            "reference_distance_mm": self.reference_distance,
            "engage_timer_active": self._engage_timer_start is not None,
            "release_timer_active": self._release_timer_start is not None,
        }

    def reset(self):
        """Reset state machine to initial state"""
        self.current_state = ShelfState.STATE_A
        self._engage_timer_start = None
        self._release_timer_start = None
