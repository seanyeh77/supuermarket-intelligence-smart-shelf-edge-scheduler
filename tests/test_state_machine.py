"""Test suite for State Machine logic (TDD)"""

import time

from src.scheduler.core.state_machine import (
    ShelfState,
    StateMachine,
    StateTransitionEvent,
)


class TestStateMachineInitialization:
    """Test State Machine initialization"""

    def test_state_machine_initializes_to_state_a(self, mock_settings):
        """State Machine should initialize to State A (Empty)"""
        sm = StateMachine(settings=mock_settings)
        assert sm.current_state == ShelfState.STATE_A
        assert sm.reference_distance == mock_settings.reference_distance_mm

    def test_state_machine_stores_configuration(self, mock_settings):
        """State Machine should store all configuration parameters"""
        sm = StateMachine(settings=mock_settings)
        assert sm.state_a_threshold == 0.90
        assert sm.state_b_threshold == 0.50
        assert sm.state_b_debounce_seconds == 1.5
        assert sm.release_threshold == 0.90
        assert sm.release_debounce_seconds == 3.0


class TestStateAEmptyLogic:
    """Test State A (Empty) logic"""

    def test_remains_in_state_a_when_distance_above_90_percent(self, mock_settings):
        """Should remain in State A when distance >= 90% of reference"""
        sm = StateMachine(settings=mock_settings)

        # Feed readings at 95%, 92%, 91% - all above threshold
        readings = [
            {"distance_mm": 2850.0, "timestamp": time.time()},
            {"distance_mm": 2760.0, "timestamp": time.time() + 0.1},
            {"distance_mm": 2730.0, "timestamp": time.time() + 0.2},
        ]

        for reading in readings:
            event = sm.process_reading(reading)
            assert sm.current_state == ShelfState.STATE_A
            assert event is None

    def test_moves_to_state_c_when_distance_drops_below_90_percent(self, mock_settings):
        """Should move to State C (Buffer) when distance drops below 90%"""
        sm = StateMachine(settings=mock_settings)

        # Start at 95%
        sm.process_reading({"distance_mm": 2850.0, "timestamp": time.time()})
        assert sm.current_state == ShelfState.STATE_A

        # Drop to 85% (between 50-90%)
        sm.process_reading({"distance_mm": 2550.0, "timestamp": time.time() + 0.1})
        assert sm.current_state == ShelfState.STATE_C


class TestStateBEngagedLogic:
    """Test State B (Engaged) logic with debouncing"""

    def test_requires_1_5s_debounce_to_enter_state_b(self, mock_settings):
        """Should require 1.5s continuous < 50% to transition to State B"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Move to State C first (at 70%)
        sm.process_reading({"distance_mm": 2100.0, "timestamp": base_time})
        assert sm.current_state == ShelfState.STATE_C

        # Drop to 40% but hold for only 1.0s (not enough)
        sm.process_reading({"distance_mm": 1200.0, "timestamp": base_time + 0.5})
        sm.process_reading({"distance_mm": 1260.0, "timestamp": base_time + 1.0})
        sm.process_reading({"distance_mm": 1230.0, "timestamp": base_time + 1.4})
        assert sm.current_state == ShelfState.STATE_C

        # Hold at 40% for 1.5s total - should transition
        event = sm.process_reading({"distance_mm": 1290.0, "timestamp": base_time + 2.0})
        assert sm.current_state == ShelfState.STATE_B
        assert event == StateTransitionEvent.ENTER_ENGAGED

    def test_resets_debounce_if_distance_rises_above_threshold(self, mock_settings):
        """Should reset debounce timer if distance rises above 50% before 1.5s"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Move to State C
        sm.process_reading({"distance_mm": 2100.0, "timestamp": base_time})
        assert sm.current_state == ShelfState.STATE_C

        # Drop to 40% and hold for 1.0s
        sm.process_reading({"distance_mm": 1200.0, "timestamp": base_time + 0.5})
        sm.process_reading({"distance_mm": 1230.0, "timestamp": base_time + 1.0})

        # Rise back to 60% - should reset debounce
        sm.process_reading({"distance_mm": 1800.0, "timestamp": base_time + 1.2})

        # Drop to 40% again - need full 1.5s from this point
        sm.process_reading({"distance_mm": 1200.0, "timestamp": base_time + 2.0})
        sm.process_reading({"distance_mm": 1260.0, "timestamp": base_time + 2.5})
        assert sm.current_state == ShelfState.STATE_C

        # Only after 1.5s from reset should it transition
        event = sm.process_reading({"distance_mm": 1230.0, "timestamp": base_time + 3.6})
        assert sm.current_state == ShelfState.STATE_B
        assert event == StateTransitionEvent.ENTER_ENGAGED


class TestStateCBufferLogic:
    """Test State C (Buffer) logic"""

    def test_stays_in_state_c_when_distance_between_50_and_90_percent(self, mock_settings):
        """Should remain in State C when distance is between 50-90%"""
        sm = StateMachine(settings=mock_settings)

        # Enter State C from State A
        sm.process_reading({"distance_mm": 2100.0, "timestamp": time.time()})
        assert sm.current_state == ShelfState.STATE_C

        # Stay in buffer zone
        readings = [
            {"distance_mm": 1950.0, "timestamp": time.time() + 0.1},
            {"distance_mm": 2100.0, "timestamp": time.time() + 0.2},
            {"distance_mm": 1650.0, "timestamp": time.time() + 0.3},
            {"distance_mm": 2550.0, "timestamp": time.time() + 0.4},
        ]

        for reading in readings:
            event = sm.process_reading(reading)
            assert sm.current_state == ShelfState.STATE_C
            assert event is None

    def test_returns_to_state_a_when_distance_exceeds_90_percent(self, mock_settings):
        """Should return to State A when distance exceeds 90% (no debounce)"""
        sm = StateMachine(settings=mock_settings)

        # Enter State C
        sm.process_reading({"distance_mm": 2100.0, "timestamp": time.time()})
        assert sm.current_state == ShelfState.STATE_C

        # Rise above 90% - immediate return to State A
        sm.process_reading({"distance_mm": 2760.0, "timestamp": time.time() + 0.1})
        assert sm.current_state == ShelfState.STATE_A


class TestReleaseLogic:
    """Test release from State B back to State A"""

    def test_requires_3s_debounce_to_release_from_state_b(self, mock_settings):
        """Should require 3.0s continuous > 90% to release from State B"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Get into State B (fast forward)
        sm.current_state = ShelfState.STATE_B

        # Rise to 95% but hold for only 2.5s (not enough)
        sm.process_reading({"distance_mm": 2850.0, "timestamp": base_time})
        sm.process_reading({"distance_mm": 2880.0, "timestamp": base_time + 1.0})
        sm.process_reading({"distance_mm": 2820.0, "timestamp": base_time + 2.0})
        assert sm.current_state == ShelfState.STATE_B

        # Hold for 3.0s - should release
        event = sm.process_reading({"distance_mm": 2760.0, "timestamp": base_time + 3.1})
        assert sm.current_state == ShelfState.STATE_A
        assert event == StateTransitionEvent.RELEASE

    def test_resets_release_debounce_if_distance_drops_below_90_percent(self, mock_settings):
        """Should reset release timer if distance drops below 90% before 3.0s"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Get into State B
        sm.current_state = ShelfState.STATE_B

        # Rise to 95% and hold for 2.0s
        sm.process_reading({"distance_mm": 2850.0, "timestamp": base_time})
        sm.process_reading({"distance_mm": 2880.0, "timestamp": base_time + 1.5})

        # Drop to 85% - should reset timer
        sm.process_reading({"distance_mm": 2550.0, "timestamp": base_time + 2.5})
        assert sm.current_state == ShelfState.STATE_B

        # Rise to 95% again - need full 3.0s from this point
        sm.process_reading({"distance_mm": 2850.0, "timestamp": base_time + 3.0})
        sm.process_reading({"distance_mm": 2880.0, "timestamp": base_time + 4.0})
        assert sm.current_state == ShelfState.STATE_B

        # Only after 3.0s from reset should it release
        event = sm.process_reading({"distance_mm": 2760.0, "timestamp": base_time + 6.1})
        assert sm.current_state == ShelfState.STATE_A
        assert event == StateTransitionEvent.RELEASE


class TestEventGeneration:
    """Test state transition event generation"""

    def test_generates_enter_engaged_event_on_a_to_b_transition(self, mock_settings):
        """Should generate ENTER_ENGAGED event when transitioning A -> B"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Stay in A
        sm.process_reading({"distance_mm": 2850.0, "timestamp": base_time})

        # Drop to engage zone and hold for 1.5s
        sm.process_reading({"distance_mm": 1200.0, "timestamp": base_time + 0.5})
        sm.process_reading({"distance_mm": 1260.0, "timestamp": base_time + 1.0})
        sm.process_reading({"distance_mm": 1230.0, "timestamp": base_time + 1.5})
        event = sm.process_reading({"distance_mm": 1290.0, "timestamp": base_time + 2.1})

        assert event == StateTransitionEvent.ENTER_ENGAGED
        assert sm.current_state == ShelfState.STATE_B

    def test_generates_release_event_on_b_to_a_transition(self, mock_settings):
        """Should generate RELEASE event when transitioning B -> A"""
        sm = StateMachine(settings=mock_settings)
        base_time = time.time()

        # Set to State B
        sm.current_state = ShelfState.STATE_B

        # Rise above 90% and hold for 3.0s
        sm.process_reading({"distance_mm": 2850.0, "timestamp": base_time})
        sm.process_reading({"distance_mm": 2880.0, "timestamp": base_time + 1.5})
        event = sm.process_reading({"distance_mm": 2820.0, "timestamp": base_time + 3.1})

        assert event == StateTransitionEvent.RELEASE
        assert sm.current_state == ShelfState.STATE_A
