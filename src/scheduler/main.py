"""Main FastAPI application entry point for Scheduler Manager"""

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from src.scheduler.api.routes import router
from src.scheduler.config import settings
from src.scheduler.core.orchestration import OrchestrationService

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global orchestration service instance
orchestrator: OrchestrationService = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager - handles startup and shutdown"""
    global orchestrator

    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Edge Service: {settings.edge_base_url}")
    logger.info(f"AI Server: {settings.ai_base_url}")

    try:
        # Initialize orchestration service
        orchestrator = OrchestrationService(settings=settings)
        await orchestrator.initialize()

        # Start orchestration (polling + scheduler)
        await orchestrator.start()

        logger.info("Scheduler Manager ready")

    except Exception as e:
        logger.error(f"Failed to start Scheduler Manager: {e}", exc_info=True)
        raise

    yield

    # Shutdown
    logger.info("Shutting down Scheduler Manager...")

    if orchestrator:
        await orchestrator.shutdown()

    logger.info("Scheduler Manager shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Smart Shelf Scheduler Manager - Brain of the Smart Shelf System",
    lifespan=lifespan,
)

# Include API routes
app.include_router(router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "docs": "/docs",
        "health": "/api/v1/health",
    }


def dev():
    """Development mode entry point - hot reload enabled"""
    uvicorn.run(
        "src.scheduler.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level="debug",
    )


def prod():
    """Production mode entry point - multi-worker"""
    uvicorn.run(
        "src.scheduler.main:app",
        host=settings.host,
        port=settings.port,
        workers=4,
        log_level="info",
    )


if __name__ == "__main__":
    dev()
