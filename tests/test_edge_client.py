"""Test suite for Edge Client (TDD)"""

from unittest.mock import Mock

import pytest
from httpx import Response

from src.scheduler.core.polling_service import EdgeClient, EdgeClientError


class TestEdgeClientInitialization:
    """Test Edge Client initialization"""

    def test_edge_client_initializes_with_settings(self, mock_settings):
        """Edge Client should initialize with settings"""
        client = EdgeClient(settings=mock_settings)
        assert client.base_url == mock_settings.edge_base_url
        assert client.timeout == mock_settings.edge_timeout


class TestEdgeHealthCheck:
    """Test Edge health check"""

    @pytest.mark.asyncio
    async def test_health_check_returns_ok_on_success(
        self, mock_settings, mock_httpx_client, mock_edge_health_response
    ):
        """Health check should return OK status on successful response"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_edge_health_response
        mock_httpx_client.get.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        result = await client.health_check()

        assert result["status"] == "OK"
        assert "timestamp" in result
        assert result["version"] == "2.0.0"
        mock_httpx_client.get.assert_called_once_with(
            f"{mock_settings.edge_base_url}/api/v1/health",
            timeout=mock_settings.edge_timeout,
        )

    @pytest.mark.asyncio
    async def test_health_check_raises_on_non_200_status(self, mock_settings, mock_httpx_client):
        """Health check should raise EdgeClientError on non-200 status"""
        # Setup mock for failure
        mock_response = Mock(spec=Response)
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_httpx_client.get.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        with pytest.raises(EdgeClientError, match="Health check failed"):
            await client.health_check()


class TestEdgeConfigPush:
    """Test Edge configuration push"""

    @pytest.mark.asyncio
    async def test_push_config_sends_correct_parameters(self, mock_settings, mock_httpx_client):
        """Push config should send read_interval and max_history"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "message": "Configuration updated",
            "updated": {
                "read_interval": 0.33,
                "max_history": 1000,
            },
        }
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        result = await client.push_config(read_interval=0.33, max_history=1000)

        assert result["success"] is True
        mock_httpx_client.post.assert_called_once()

        call_args = mock_httpx_client.post.call_args
        assert call_args[0][0] == f"{mock_settings.edge_base_url}/api/v1/config"
        assert call_args[1]["json"]["read_interval"] == 0.33
        assert call_args[1]["json"]["max_history"] == 1000


class TestEdgeHistoryPolling:
    """Test Edge sensor history polling"""

    @pytest.mark.asyncio
    async def test_get_distance_history_returns_readings(
        self, mock_settings, mock_httpx_client, mock_edge_history_response
    ):
        """Get distance history should return sensor readings"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_edge_history_response
        mock_httpx_client.get.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        result = await client.get_distance_history(time_range_ms=1000)

        assert result["sensor_name"] == "distance"
        assert result["count"] == len(mock_edge_history_response["readings"])
        assert len(result["readings"]) > 0

        mock_httpx_client.get.assert_called_once()
        call_args = mock_httpx_client.get.call_args
        assert "/api/v1/sensors/distance/history" in call_args[0][0]
        assert call_args[1]["params"]["time_range_ms"] == 1000

    @pytest.mark.asyncio
    async def test_get_distance_history_uses_default_time_range(
        self, mock_settings, mock_httpx_client, mock_edge_history_response
    ):
        """Get distance history should use default time_range_ms from settings"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_edge_history_response
        mock_httpx_client.get.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        await client.get_distance_history()

        call_args = mock_httpx_client.get.call_args
        assert call_args[1]["params"]["time_range_ms"] == mock_settings.polling_time_range_ms


class TestEdgeCameraCapture:
    """Test Edge camera capture"""

    @pytest.mark.asyncio
    async def test_capture_camera_returns_base64_image(
        self, mock_settings, mock_httpx_client, mock_camera_capture_response
    ):
        """Capture camera should return Base64 encoded image"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_camera_capture_response
        mock_httpx_client.get.return_value = mock_response

        # Test
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        result = await client.capture_camera()

        assert "image" in result
        assert result["width"] == 640
        assert result["height"] == 480
        assert "timestamp" in result
        assert result["format"] == "jpeg"

        mock_httpx_client.get.assert_called_once_with(
            f"{mock_settings.edge_base_url}/api/v1/camera/capture",
            timeout=mock_settings.edge_timeout,
        )


class TestEdgeClientContextManager:
    """Test Edge Client as async context manager"""

    @pytest.mark.asyncio
    async def test_client_can_be_used_as_context_manager(self, mock_settings):
        """Edge Client should work as async context manager"""
        async with EdgeClient(settings=mock_settings) as client:
            assert client is not None
            assert client._client is not None

    @pytest.mark.asyncio
    async def test_client_closes_on_exit(self, mock_settings, mock_httpx_client):
        """Edge Client should close httpx client on exit"""
        client = EdgeClient(settings=mock_settings)
        client._client = mock_httpx_client

        await client.__aexit__(None, None, None)

        mock_httpx_client.aclose.assert_called_once()
