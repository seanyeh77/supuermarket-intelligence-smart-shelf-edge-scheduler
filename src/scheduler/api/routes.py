"""FastAPI routes for Scheduler Manager API"""

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from src.scheduler.api.models import (
    HealthResponse,
    ManualTriggerRequest,
    ManualTriggerResponse,
    StateInfoResponse,
    StatusResponse,
)

logger = logging.getLogger(__name__)

# Router for API endpoints
router = APIRouter(prefix="/api/v1", tags=["scheduler"])


def get_orchestrator():
    """Dependency to get orchestration service instance"""
    from src.scheduler.main import orchestrator

    if orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestration service not initialized")
    return orchestrator


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.

    Returns service health status, timestamp, version, and environment.
    """
    from src.scheduler.config import settings

    return HealthResponse(
        status="OK",
        timestamp=time.time(),
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/status", response_model=StatusResponse)
async def get_status(orchestrator=Depends(get_orchestrator)):
    """
    Get system status.

    Returns orchestration status, state machine info, and configuration.
    """
    from src.scheduler.config import settings

    status = orchestrator.get_status()
    state_info = status["state_machine"]

    return StatusResponse(
        running=status["is_running"],
        current_state=state_info["current_state"],
        reference_distance_mm=state_info["reference_distance_mm"],
        polling_interval=status["polling_interval"],
        scheduler_running=status["scheduler_running"],
        edge_url=settings.edge_base_url,
        ai_url=settings.ai_base_url,
    )


@router.get("/state", response_model=StateInfoResponse)
async def get_state(orchestrator=Depends(get_orchestrator)):
    """
    Get current state machine information.

    Returns detailed state machine status including timers and window size.
    """
    state_info = orchestrator.state_machine.get_state_info()

    return StateInfoResponse(
        current_state=state_info["current_state"],
        reference_distance_mm=state_info["reference_distance_mm"],
        engage_timer_active=state_info["engage_timer_active"],
        release_timer_active=state_info["release_timer_active"],
    )


@router.post("/trigger", response_model=ManualTriggerResponse)
async def manual_trigger(request: ManualTriggerRequest, orchestrator=Depends(get_orchestrator)):
    """
    Manually trigger an action.

    Supported actions:
    - `engagement`: Trigger camera + AI analysis (as if A->B transition)
    - `stock_check`: Trigger stock check (camera + AI stock analysis)
    """
    try:
        if request.action == "engagement":
            result = await orchestrator._handle_engagement_action()
            return ManualTriggerResponse(
                success=True,
                action="engagement",
                result=result,
            )
        elif request.action == "stock_check":
            result = await orchestrator._handle_stock_check_action()
            return ManualTriggerResponse(
                success=True,
                action="stock_check",
                result=result,
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid action: {request.action}. Use 'engagement' or 'stock_check'.",
            )
    except Exception as e:
        logger.error(f"Manual trigger failed: {e}", exc_info=True)
        return ManualTriggerResponse(
            success=False,
            action=request.action,
            error=str(e),
        )


@router.get("/readings")
async def get_recent_readings(
    count: int = 10, orchestrator=Depends(get_orchestrator)
) -> dict[str, Any]:
    """
    Get recent sensor readings from state machine sliding window.

    Args:
        count: Number of recent readings to return (default: 10)

    Returns:
        Recent sensor readings
    """
    readings = orchestrator.state_machine.get_recent_readings(count=count)

    return {
        "count": len(readings),
        "readings": readings,
    }


@router.post("/control/start")
async def start_orchestration(orchestrator=Depends(get_orchestrator)):
    """
    Start the orchestration service (polling + scheduler).
    """
    try:
        await orchestrator.start()
        return {"success": True, "message": "Orchestration started"}
    except Exception as e:
        logger.error(f"Failed to start orchestration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/control/stop")
async def stop_orchestration(orchestrator=Depends(get_orchestrator)):
    """
    Stop the orchestration service (polling + scheduler).
    """
    try:
        await orchestrator.stop()
        return {"success": True, "message": "Orchestration stopped"}
    except Exception as e:
        logger.error(f"Failed to stop orchestration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
