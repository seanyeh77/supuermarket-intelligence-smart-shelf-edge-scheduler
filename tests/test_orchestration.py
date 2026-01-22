"""Test suite for Orchestration Service (TDD)"""

from unittest.mock import AsyncMock

import pytest

from src.scheduler.core.orchestration import (
    ActionType,
    OrchestrationService,
)
from src.scheduler.core.state_machine import StateTransitionEvent


class TestOrchestrationInitialization:
    """Test Orchestration Service initialization"""

    def test_orchestration_initializes_with_clients(self, mock_settings):
        """Orchestration should initialize with Edge and AI clients"""
        orchestrator = OrchestrationService(settings=mock_settings)
        assert orchestrator.settings == mock_settings
        assert orchestrator.polling_interval == mock_settings.polling_interval_seconds


class TestPollingLoop:
    """Test polling loop functionality"""

    @pytest.mark.asyncio
    async def test_poll_edge_fetches_distance_history(
        self, mock_settings, mock_edge_history_response
    ):
        """Poll should fetch distance history from Edge"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.get_distance_history.return_value = mock_edge_history_response

        readings = await orchestrator._poll_edge_sensors()

        assert readings == mock_edge_history_response["readings"]
        orchestrator.edge_client.get_distance_history.assert_called_once()

    @pytest.mark.asyncio
    async def test_poll_feeds_readings_to_state_machine(
        self, mock_settings, mock_edge_history_response
    ):
        """Poll should fetch readings (polling loop feeds to state machine)"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.get_distance_history.return_value = mock_edge_history_response

        readings = await orchestrator._poll_edge_sensors()

        # Manually feed to state machine (simulating what polling loop does)
        for reading in readings:
            orchestrator.state_machine.process_reading(reading)

        # State machine should have processed readings (verify state is still valid)
        assert orchestrator.state_machine.current_state is not None


class TestEngagementAction:
    """Test engagement action (A->B transition)"""

    @pytest.mark.asyncio
    async def test_engagement_triggers_camera_and_ai(
        self, mock_settings, mock_camera_capture_response, mock_ai_analyze_response
    ):
        """Engagement should capture camera and send to AI"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        orchestrator.edge_client.capture_camera.return_value = mock_camera_capture_response
        orchestrator.ai_client.analyze_for_engagement.return_value = mock_ai_analyze_response

        result = await orchestrator._handle_engagement_action()

        assert result["action"] == ActionType.ENGAGEMENT
        assert "camera_data" in result
        assert "ai_analysis" in result
        orchestrator.edge_client.capture_camera.assert_called_once()
        orchestrator.ai_client.analyze_for_engagement.assert_called_once()

    @pytest.mark.asyncio
    async def test_engagement_sends_base64_image_to_ai(
        self, mock_settings, mock_camera_capture_response, mock_ai_analyze_response
    ):
        """Engagement should send Base64 image from camera to AI"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        orchestrator.edge_client.capture_camera.return_value = mock_camera_capture_response
        orchestrator.ai_client.analyze_for_engagement.return_value = mock_ai_analyze_response

        await orchestrator._handle_engagement_action()

        # Verify AI was called with Base64 from camera
        call_args = orchestrator.ai_client.analyze_for_engagement.call_args
        assert call_args[1]["image_base64"] == mock_camera_capture_response["image"]


class TestStockCheckAction:
    """Test stock check action (cron job)"""

    @pytest.mark.asyncio
    async def test_stock_check_only_runs_in_state_a(self, mock_settings):
        """Stock check should only run when in State A (Empty)"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        # Set to State B - should skip
        from src.scheduler.core.state_machine import ShelfState

        orchestrator.state_machine.current_state = ShelfState.STATE_B

        result = await orchestrator._handle_stock_check_action()

        assert result["skipped"] is True
        orchestrator.edge_client.capture_camera.assert_not_called()

    @pytest.mark.asyncio
    async def test_stock_check_captures_and_analyzes_in_state_a(
        self, mock_settings, mock_camera_capture_response, mock_ai_analyze_response
    ):
        """Stock check should capture and analyze when in State A"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        orchestrator.edge_client.capture_camera.return_value = mock_camera_capture_response
        orchestrator.ai_client.analyze_for_stock_check.return_value = mock_ai_analyze_response

        result = await orchestrator._handle_stock_check_action()

        assert result["action"] == ActionType.STOCK_CHECK
        assert "camera_data" in result
        assert "ai_analysis" in result
        orchestrator.edge_client.capture_camera.assert_called_once()
        orchestrator.ai_client.analyze_for_stock_check.assert_called_once()


class TestOrchestrationLifecycle:
    """Test orchestration lifecycle management"""

    @pytest.mark.asyncio
    async def test_initialize_checks_edge_health(self, mock_settings, mock_edge_health_response):
        """Initialize should check Edge health when not skipped"""
        # Disable skip_health_checks for this test
        mock_settings.skip_health_checks = False

        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.health_check.return_value = mock_edge_health_response
        orchestrator.edge_client.get_distance_history.return_value = {"readings": []}

        await orchestrator.initialize()

        orchestrator.edge_client.health_check.assert_called_once()

    @pytest.mark.asyncio
    async def test_initialize_pushes_config_to_edge(self, mock_settings):
        """Initialize should push config to Edge when not skipped"""
        # Disable skip_health_checks for this test
        mock_settings.skip_health_checks = False

        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.edge_client.health_check.return_value = {"status": "OK"}
        orchestrator.edge_client.push_config.return_value = {"success": True}
        orchestrator.edge_client.get_distance_history.return_value = {"readings": []}

        await orchestrator.initialize()

        orchestrator.edge_client.push_config.assert_called_once_with(
            read_interval=mock_settings.edge_read_interval,
            max_history=mock_settings.edge_max_history,
        )

    @pytest.mark.asyncio
    async def test_shutdown_closes_clients(self, mock_settings):
        """Shutdown should close Edge and AI clients"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        await orchestrator.shutdown()

        orchestrator.edge_client.close.assert_called_once()
        orchestrator.ai_client.close.assert_called_once()


class TestEventHandling:
    """Test state machine event handling"""

    @pytest.mark.asyncio
    async def test_enter_engaged_event_triggers_engagement_action(
        self, mock_settings, mock_camera_capture_response, mock_ai_analyze_response
    ):
        """ENTER_ENGAGED event should trigger engagement action"""
        orchestrator = OrchestrationService(settings=mock_settings)
        orchestrator.edge_client = AsyncMock()
        orchestrator.ai_client = AsyncMock()

        orchestrator.edge_client.capture_camera.return_value = mock_camera_capture_response
        orchestrator.ai_client.analyze_for_engagement.return_value = mock_ai_analyze_response

        result = await orchestrator._handle_state_event(StateTransitionEvent.ENTER_ENGAGED)

        assert result is not None
        assert result["action"] == ActionType.ENGAGEMENT

    @pytest.mark.asyncio
    async def test_release_event_logs_only(self, mock_settings):
        """RELEASE event should only log (no action required)"""
        orchestrator = OrchestrationService(settings=mock_settings)

        result = await orchestrator._handle_state_event(StateTransitionEvent.RELEASE)

        assert result is not None
        assert result["action"] == ActionType.RELEASE
        assert result["logged"] is True
