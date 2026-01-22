"""AI Server HTTP Client - Image Analysis

Connects to the AI Server via REST API to:
- Analyze images for face/body/gaze detection
- Estimate distance from camera
- Support different analysis profiles (engagement, stock check)
"""

import base64
import io
from typing import Any

import httpx

from src.scheduler.config import Settings


class AIClientError(Exception):
    """Exception raised for AI Client errors"""

    pass


class AIClient:
    """HTTP Client for AI Server communication"""

    def __init__(self, settings: Settings):
        """
        Initialize AI Client.

        Args:
            settings: Application settings with AI configuration
        """
        self.base_url = settings.ai_base_url
        self.endpoint_path = settings.ai_endpoint_path
        self.timeout = settings.ai_timeout
        self._settings = settings
        self._client: httpx.AsyncClient

    async def __aenter__(self):
        """Async context manager entry"""
        self._client = httpx.AsyncClient()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self._client:
            await self._client.aclose()

    def _ensure_client(self):
        """Ensure httpx client is initialized"""
        if self._client is None:
            self._client = httpx.AsyncClient()

    async def analyze_image(
        self,
        image_base64: str,
        detect_face: bool = False,
        detect_body: bool = False,
        include_gaze: bool = False,
        include_distance: bool = False,
    ) -> dict[str, Any]:
        """
        Analyze uploaded image for face/body/gaze detection.

        Args:
            image_base64: Base64 encoded image data
            detect_face: Include face detection result
            detect_body: Include body detection result
            include_gaze: Include gaze coordinates
            include_distance: Include distance estimation

        Returns:
            Analysis response with requested detection results

        Raises:
            AIClientError: If analysis fails
        """
        self._ensure_client()

        # Decode Base64 to bytes
        try:
            image_bytes = base64.b64decode(image_base64)
        except Exception as e:
            raise AIClientError(f"Failed to decode Base64 image: {str(e)}") from e

        # Prepare multipart/form-data
        files = {"image": ("image.jpg", io.BytesIO(image_bytes), "image/jpeg")}

        # Query parameters
        params = {
            "detect_face": detect_face,
            "detect_body": detect_body,
            "include_gaze": include_gaze,
            "include_distance": include_distance,
        }

        try:
            response = await self._client.post(
                f"{self.base_url}{self.endpoint_path}",
                files=files,
                params=params,
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise AIClientError(
                    f"AI analysis failed with status {response.status_code}: {response.text}"
                )

            return response.json()

        except httpx.HTTPError as e:
            raise AIClientError(f"AI analysis request failed: {str(e)}") from e

    async def analyze_for_engagement(self, image_base64: str) -> dict[str, Any]:
        """
        Analyze image for engagement detection (A->B transition).

        Uses full detection: face, body, gaze, distance.

        Args:
            image_base64: Base64 encoded image data

        Returns:
            Full analysis response
        """
        return await self.analyze_image(
            image_base64=image_base64,
            detect_face=True,
            detect_body=True,
            include_gaze=True,
            include_distance=True,
        )

    async def analyze_for_stock_check(self, image_base64: str) -> dict[str, Any]:
        """
        Analyze image for stock check (cron job).

        Focuses on body detection and distance only.

        Args:
            image_base64: Base64 encoded image data

        Returns:
            Stock check analysis response
        """
        return await self.analyze_image(
            image_base64=image_base64,
            detect_face=False,
            detect_body=True,
            include_gaze=False,
            include_distance=True,
        )

    async def close(self):
        """Close the HTTP client"""
        if self._client:
            await self._client.aclose()
