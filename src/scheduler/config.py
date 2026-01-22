"""Configuration management for Scheduler Manager"""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Smart Shelf Scheduler Manager"
    app_version: str = "2.0.0"
    environment: Literal["development", "production"] = "development"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    log_level: str = "info"

    # Edge Service
    edge_base_url: str = "http://localhost:8001"
    edge_timeout: float = 5.0
    edge_read_interval: float = 0.33  # seconds
    edge_max_history: int = 1000

    # AI Server
    ai_base_url: str = "http://localhost:8080"
    ai_endpoint_path: str = "/analyze"  # AI analysis endpoint path
    ai_timeout: float = 30.0

    # State Machine Configuration
    reference_distance_mm: float = 3000.0  # Reference distance in mm
    state_a_threshold: float = 0.90  # Empty: distance >= ref * 90%
    state_b_threshold: float = 0.50  # Engaged: distance < ref * 50%
    state_b_debounce_seconds: float = 1.5  # Hold for 1.5s to trigger
    release_threshold: float = 0.90  # Release: distance > ref * 90%
    release_debounce_seconds: float = 3.0  # Hold for 3.0s to release

    # Polling Configuration
    polling_interval_seconds: float = 5.0  # 5 seconds interval
    polling_time_range_ms: int = 5000  # 5 seconds of history

    # Development Options
    skip_health_checks: bool = False  # Skip health checks on startup

    # CSV Logging Configuration
    csv_logging_enabled: bool = True  # Enable CSV logging
    csv_log_directory: str = "logs"  # Directory for CSV log files

    # Stock Check Configuration
    stock_check_interval_minutes: int = 5  # Run stock check every 5 minutes

    # Redis (optional for state persistence)
    redis_enabled: bool = False
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    @property
    def is_development(self) -> bool:
        """Check if running in development mode"""
        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode"""
        return self.environment == "production"


# Global settings instance
settings = Settings()
