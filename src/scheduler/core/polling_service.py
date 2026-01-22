"""Edge Service HTTP Client - Polling and Camera Control

Connects to the Thin Edge Client via REST API to:
- Check health status
- Push configuration (read_interval, max_history)
- Poll sensor distance history (1Hz)
- Trigger camera captures
"""

from typing import Any

import httpx

from src.scheduler.config import Settings


class EdgeClientError(Exception):
    """Exception raised for Edge Client errors"""

    pass


class EdgeClient:
    """HTTP Client for Edge Service communication"""

    def __init__(self, settings: Settings):
        """
        Initialize Edge Client.

        Args:
            settings: Application settings with Edge configuration
        """
        self.base_url = settings.edge_base_url
        self.timeout = settings.edge_timeout
        self._settings = settings
        self._client: httpx.AsyncClient | None = None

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

    async def health_check(self) -> dict[str, Any]:
        """
        Check Edge service health.

        Returns:
            Health check response with status, timestamp, version

        Raises:
            EdgeClientError: If health check fails
        """
        self._ensure_client()

        try:
            response = await self._client.get(
                f"{self.base_url}/api/v1/health",
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise EdgeClientError(
                    f"Health check failed with status {response.status_code}: {response.text}"
                )

            return response.json()

        except httpx.HTTPError as e:
            raise EdgeClientError(f"Health check request failed: {str(e)}") from e

    async def push_config(
        self,
        read_interval: float | None = None,
        max_history: int | None = None,
        sensor_enabled: bool | None = None,
    ) -> dict[str, Any]:
        """
        Push configuration to Edge service.

        Args:
            read_interval: Read interval in seconds (e.g., 0.33)
            max_history: Maximum history entries (e.g., 1000)
            sensor_enabled: Enable/disable sensor reading

        Returns:
            Configuration update response

        Raises:
            EdgeClientError: If config push fails
        """
        self._ensure_client()

        # Build config payload
        config = {}
        if read_interval is not None:
            config["read_interval"] = read_interval
        if max_history is not None:
            config["max_history"] = max_history
        if sensor_enabled is not None:
            config["sensor_enabled"] = sensor_enabled

        try:
            response = await self._client.post(
                f"{self.base_url}/api/v1/config",
                json=config,
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise EdgeClientError(
                    f"Config push failed with status {response.status_code}: {response.text}"
                )

            return response.json()

        except httpx.HTTPError as e:
            raise EdgeClientError(f"Config push request failed: {str(e)}") from e

    async def get_distance_history(self, time_range_ms: int | None = None) -> dict[str, Any]:
        """
        Get distance sensor reading history.

        Args:
            time_range_ms: Time range in milliseconds (default: from settings)

        Returns:
            Sensor history response with readings array

        Raises:
            EdgeClientError: If history request fails
        """
        self._ensure_client()

        if time_range_ms is None:
            time_range_ms = self._settings.polling_time_range_ms

        try:
            response = await self._client.get(
                f"{self.base_url}/api/v1/sensors/distance/history",
                params={"time_range_ms": time_range_ms},
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise EdgeClientError(
                    f"History request failed with status {response.status_code}: {response.text}"
                )

            return response.json()

        except httpx.HTTPError as e:
            raise EdgeClientError(f"History request failed: {str(e)}") from e

    async def capture_camera(self) -> dict[str, Any]:
        """
        Trigger camera capture and get Base64 encoded image.

        Returns:
            Camera capture response with Base64 image, width, height, timestamp

        Raises:
            EdgeClientError: If camera capture fails
        """
        self._ensure_client()

        try:
            response = await self._client.get(
                f"{self.base_url}/api/v1/camera/capture",
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise EdgeClientError(
                    f"Camera capture failed with status {response.status_code}: {response.text}"
                )

            return response.json()

        except httpx.HTTPError as e:
            raise EdgeClientError(f"Camera capture request failed: {str(e)}") from e

    async def close(self):
        """Close the HTTP client"""
        if self._client:
            await self._client.aclose()
