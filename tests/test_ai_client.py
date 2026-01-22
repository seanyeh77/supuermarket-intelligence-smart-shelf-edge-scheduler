"""Test suite for AI Client (TDD)"""

from unittest.mock import Mock

import pytest
from httpx import Response

from src.scheduler.core.ai_client import AIClient, AIClientError


class TestAIClientInitialization:
    """Test AI Client initialization"""

    def test_ai_client_initializes_with_settings(self, mock_settings):
        """AI Client should initialize with settings"""
        client = AIClient(settings=mock_settings)
        assert client.base_url == mock_settings.ai_base_url
        assert client.timeout == mock_settings.ai_timeout


class TestAIAnalyzeImage:
    """Test AI image analysis"""

    @pytest.mark.asyncio
    async def test_analyze_image_sends_base64_as_multipart(
        self, mock_settings, mock_httpx_client, mock_ai_analyze_response
    ):
        """Analyze should send Base64 image as multipart/form-data"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_ai_analyze_response
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        # Small test image (1x1 red pixel JPEG in Base64)
        test_image_base64 = (
            "/9j/4AAQSkZJRgABAQEAYABgAAD/"
            "2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
            "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBD"
            "AQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIy"
            "MjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAB"
            "AAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAv/"
            "xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAA"
            "AAAAAAAAAAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMB"
            "AAIRAxEAPwCqAA//2Q=="
        )

        result = await client.analyze_image(
            image_base64=test_image_base64,
            detect_face=True,
            detect_body=True,
            include_gaze=True,
            include_distance=True,
        )

        assert result["face_detected"] is True
        assert result["body_detected"] is True
        assert "gaze_x" in result
        assert "gaze_y" in result
        assert "distance_mm" in result

        # Verify multipart upload was called
        mock_httpx_client.post.assert_called_once()
        call_args = mock_httpx_client.post.call_args
        assert "/analyze" in call_args[0][0]
        assert "files" in call_args[1]

    @pytest.mark.asyncio
    async def test_analyze_image_uses_query_parameters(
        self, mock_settings, mock_httpx_client, mock_ai_analyze_response
    ):
        """Analyze should include query parameters for detection options"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_ai_analyze_response
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        # Use valid Base64 data (encodes to "test")
        test_image_base64 = "dGVzdA=="

        await client.analyze_image(
            image_base64=test_image_base64,
            detect_face=True,
            detect_body=False,
            include_gaze=True,
            include_distance=False,
        )

        call_args = mock_httpx_client.post.call_args
        params = call_args[1]["params"]
        assert params["detect_face"] is True
        assert params["detect_body"] is False
        assert params["include_gaze"] is True
        assert params["include_distance"] is False

    @pytest.mark.asyncio
    async def test_analyze_image_defaults_to_all_false(
        self, mock_settings, mock_httpx_client, mock_ai_analyze_response
    ):
        """Analyze should default all detection options to False"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        # Use valid Base64 data
        await client.analyze_image(image_base64="dGVzdA==")

        call_args = mock_httpx_client.post.call_args
        params = call_args[1]["params"]
        assert params.get("detect_face", False) is False
        assert params.get("detect_body", False) is False
        assert params.get("include_gaze", False) is False
        assert params.get("include_distance", False) is False

    @pytest.mark.asyncio
    async def test_analyze_image_raises_on_400_error(self, mock_settings, mock_httpx_client):
        """Analyze should raise AIClientError on 400 Bad Request"""
        # Setup mock for failure
        mock_response = Mock(spec=Response)
        mock_response.status_code = 400
        mock_response.text = "No image file provided"
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        # Use valid Base64 but server returns 400
        with pytest.raises(AIClientError, match="AI analysis failed"):
            await client.analyze_image(image_base64="dGVzdA==")


class TestAIAnalyzeProfiles:
    """Test different AI analysis profiles"""

    @pytest.mark.asyncio
    async def test_analyze_for_engagement_uses_full_detection(
        self, mock_settings, mock_httpx_client, mock_ai_analyze_response
    ):
        """Engagement analysis should use all detection options"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_ai_analyze_response
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        await client.analyze_for_engagement(image_base64="test_data")

        call_args = mock_httpx_client.post.call_args
        params = call_args[1]["params"]
        assert params["detect_face"] is True
        assert params["detect_body"] is True
        assert params["include_gaze"] is True
        assert params["include_distance"] is True

    @pytest.mark.asyncio
    async def test_analyze_for_stock_check_uses_body_detection(
        self, mock_settings, mock_httpx_client, mock_ai_analyze_response
    ):
        """Stock check analysis should focus on body/distance only"""
        # Setup mock
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_ai_analyze_response
        mock_httpx_client.post.return_value = mock_response

        # Test
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        await client.analyze_for_stock_check(image_base64="test_data")

        call_args = mock_httpx_client.post.call_args
        params = call_args[1]["params"]
        assert params["detect_body"] is True
        assert params["include_distance"] is True
        # Face and gaze not needed for stock check
        assert params.get("detect_face", False) is False
        assert params.get("include_gaze", False) is False


class TestAIClientContextManager:
    """Test AI Client as async context manager"""

    @pytest.mark.asyncio
    async def test_client_can_be_used_as_context_manager(self, mock_settings):
        """AI Client should work as async context manager"""
        async with AIClient(settings=mock_settings) as client:
            assert client is not None
            assert client._client is not None

    @pytest.mark.asyncio
    async def test_client_closes_on_exit(self, mock_settings, mock_httpx_client):
        """AI Client should close httpx client on exit"""
        client = AIClient(settings=mock_settings)
        client._client = mock_httpx_client

        await client.__aexit__(None, None, None)

        mock_httpx_client.aclose.assert_called_once()
