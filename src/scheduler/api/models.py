"""Pydantic models for API requests and responses"""

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response"""

    status: str = Field(..., description="Service health status")
    timestamp: float = Field(..., description="Current timestamp")
    version: str = Field(..., description="Service version")
    environment: str = Field(..., description="Environment (dev/prod)")


class StatusResponse(BaseModel):
    """System status response"""

    running: bool = Field(..., description="Whether orchestration is running")
    current_state: str = Field(..., description="Current shelf state (A/B/C)")
    reference_distance_mm: float = Field(..., description="Reference distance in mm")
    polling_interval: float = Field(..., description="Polling interval in seconds")
    scheduler_running: bool = Field(..., description="Whether scheduler is running")
    edge_url: str = Field(..., description="Edge service URL")
    ai_url: str = Field(..., description="AI server URL")


class StateInfoResponse(BaseModel):
    """State machine information response"""

    current_state: str = Field(..., description="Current state (EMPTY/ENGAGED/BUFFER)")
    reference_distance_mm: float = Field(..., description="Reference distance")
    engage_timer_active: bool = Field(..., description="Whether engage timer is running")
    release_timer_active: bool = Field(..., description="Whether release timer is running")


class ManualTriggerRequest(BaseModel):
    """Manual action trigger request"""

    action: str = Field(..., description="Action type: 'engagement' or 'stock_check'")


class ManualTriggerResponse(BaseModel):
    """Manual action trigger response"""

    success: bool = Field(..., description="Whether action succeeded")
    action: str = Field(..., description="Action type executed")
    result: dict[str, Any] | None = Field(None, description="Action result data")
    error: str | None = Field(None, description="Error message if failed")


class ErrorResponse(BaseModel):
    """Error response"""

    error: str = Field(..., description="Error message")
    detail: str | None = Field(None, description="Detailed error information")
