"""Tests for Reference Distance Initialization

This module tests the automatic calculation of reference distance (Ref_Dist)
from background sensor readings on system startup.
"""

from unittest.mock import AsyncMock

import pytest

from src.scheduler.config import Settings
from src.scheduler.core.orchestration import OrchestrationService


@pytest.fixture
def mock_settings():
    """Create mock settings for testing"""
    return Settings(
        edge_base_url="http://localhost:8001",
        ai_base_url="http://localhost:8082",
        reference_distance_mm=3000.0,  # Default fallback value
        polling_time_range_ms=1000,
        skip_health_checks=True,
    )


@pytest.fixture
def mock_distance_readings():
    """Mock distance readings from Edge service"""
    return {
        "readings": [
            {"distance_mm": 950.0, "timestamp": 1000.0},
            {"distance_mm": 960.0, "timestamp": 1001.0},
            {"distance_mm": 955.0, "timestamp": 1002.0},
            {"distance_mm": 965.0, "timestamp": 1003.0},
            {"distance_mm": 958.0, "timestamp": 1004.0},
            {"distance_mm": 962.0, "timestamp": 1005.0},
            {"distance_mm": 952.0, "timestamp": 1006.0},
            {"distance_mm": 957.0, "timestamp": 1007.0},
            {"distance_mm": 963.0, "timestamp": 1008.0},
            {"distance_mm": 959.0, "timestamp": 1009.0},
            {"distance_mm": 961.0, "timestamp": 1010.0},
            {"distance_mm": 954.0, "timestamp": 1011.0},
        ]
    }


class TestReferenceDistanceInitialization:
    """Test reference distance calculation on startup"""

    @pytest.mark.asyncio
    async def test_calculates_reference_distance_from_readings(
        self, mock_settings, mock_distance_readings
    ):
        """Should calculate reference distance from 10 seconds of background readings"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.get_distance_history.return_value = mock_distance_readings

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Should have called Edge to get 10 seconds of history
        orchestrator.edge_client.get_distance_history.assert_called_once_with(
            time_range_ms=10000  # 10 seconds
        )

        # Should calculate average of all readings
        distances = [r["distance_mm"] for r in mock_distance_readings["readings"]]
        expected_avg = sum(distances) / len(distances)

        assert orchestrator.state_machine.reference_distance == pytest.approx(
            expected_avg, rel=0.01
        )
        # Average should be around 958.0mm
        assert 955.0 < orchestrator.state_machine.reference_distance < 965.0

    @pytest.mark.asyncio
    async def test_calculates_average_from_any_readings(self, mock_settings):
        """Should calculate average from any available readings (even if < 10)"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()

        # Return only 5 readings
        orchestrator.edge_client.get_distance_history.return_value = {
            "readings": [
                {"distance_mm": 950.0, "timestamp": 1000.0},
                {"distance_mm": 960.0, "timestamp": 1001.0},
                {"distance_mm": 955.0, "timestamp": 1002.0},
                {"distance_mm": 965.0, "timestamp": 1003.0},
                {"distance_mm": 958.0, "timestamp": 1004.0},
            ]
        }

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Should calculate average of the 5 readings
        expected_avg = (950.0 + 960.0 + 955.0 + 965.0 + 958.0) / 5
        assert orchestrator.state_machine.reference_distance == pytest.approx(
            expected_avg, rel=0.01
        )

    @pytest.mark.asyncio
    async def test_uses_default_when_no_readings(self, mock_settings):
        """Should use configured default when no readings available"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()

        # Return empty readings
        orchestrator.edge_client.get_distance_history.return_value = {"readings": []}

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Should fall back to configured default
        assert orchestrator.state_machine.reference_distance == mock_settings.reference_distance_mm

    @pytest.mark.asyncio
    async def test_uses_default_on_edge_error(self, mock_settings):
        """Should use configured default when Edge service fails"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()

        # Simulate Edge service error
        orchestrator.edge_client.get_distance_history.side_effect = Exception(
            "Edge service unavailable"
        )

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Should fall back to configured default
        assert orchestrator.state_machine.reference_distance == mock_settings.reference_distance_mm

    @pytest.mark.asyncio
    async def test_reference_distance_used_in_state_machine(
        self, mock_settings, mock_distance_readings
    ):
        """Calculated reference distance should be used for state transitions"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.get_distance_history.return_value = mock_distance_readings

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Get calculated reference
        ref_dist = orchestrator.state_machine.reference_distance

        # Verify state machine uses this for threshold calculations
        # Empty state: distance >= ref * 90%
        threshold_a = ref_dist * mock_settings.state_a_threshold
        assert threshold_a == pytest.approx(ref_dist * 0.90, rel=0.01)

        # Engaged state: distance < ref * 50%
        threshold_b = ref_dist * mock_settings.state_b_threshold
        assert threshold_b == pytest.approx(ref_dist * 0.50, rel=0.01)

    @pytest.mark.asyncio
    async def test_logs_calculated_reference_distance_details(
        self, mock_settings, mock_distance_readings, caplog
    ):
        """Should log details about calculated reference distance"""
        import logging

        caplog.set_level(logging.INFO)

        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.get_distance_history.return_value = mock_distance_readings

        # Initialize reference distance
        await orchestrator._initialize_reference_distance()

        # Should log initialization message
        assert "前 10 秒" in caplog.text

        # Should log calculated value with statistics
        assert "Reference distance calculated from" in caplog.text
        assert "readings (10s):" in caplog.text
        assert "min:" in caplog.text
        assert "max:" in caplog.text
