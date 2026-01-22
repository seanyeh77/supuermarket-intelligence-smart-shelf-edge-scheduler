# Smart Shelf Scheduler Manager

Orchestration service that coordinates sensor polling, state management, and AI analysis for the Smart Shelf system.

## Features

- **State Machine**: 3-state logic (Empty/Engaged/Buffer) with debouncing
- **Sensor Polling**: Continuous distance monitoring from Edge service
- **AI Integration**: Automated triggers for customer engagement and stock checks
- **REST API**: Health checks, status monitoring, and manual controls
- **CSV Logging**: Comprehensive event and analysis logging

## Tech Stack

- Python 3.12+ with FastAPI
- uv for dependency management
- Docker with multi-stage builds
- APScheduler for background tasks

## Quick Start

### Docker Deployment (Recommended)

```bash
# Start service
docker compose up -d

# View logs
docker compose logs -f scheduler

# Stop service
docker compose down
```

The service runs on port 8000 using **host network mode** for direct access to Edge and AI services on localhost.

### Local Development

```bash
# Install dependencies
uv sync --all-extras

# Run development server
uv run dev

# Run tests
uv run pytest -v
```

## Configuration

Configure via environment variables in [docker-compose.yml](docker-compose.yml):

### Core Services
- `EDGE_BASE_URL` - Edge service endpoint (default: `http://127.0.0.1:8001`)
- `AI_BASE_URL` - AI server endpoint (default: `http://127.0.0.1:8080`)

### State Machine
- `REFERENCE_DISTANCE_MM` - Reference distance (default: `1000.0`)
- `STATE_A_THRESHOLD` - Empty threshold at 90% (default: `0.90`)
- `STATE_B_THRESHOLD` - Engaged threshold at 50% (default: `0.50`)
- `STATE_B_DEBOUNCE_SECONDS` - Engagement debounce (default: `1.5`)
- `RELEASE_DEBOUNCE_SECONDS` - Release debounce (default: `3.0`)

### Polling & Scheduling
- `POLLING_INTERVAL_SECONDS` - Polling frequency (default: `1.0`)
- `STOCK_CHECK_INTERVAL_MINUTES` - Stock check frequency (default: `5`)

## API Endpoints

- `GET /` - Service info
- `GET /api/v1/health` - Health check
- `GET /api/v1/status` - System status
- `GET /api/v1/state` - State machine details
- `POST /api/v1/trigger` - Manual trigger
- `POST /api/v1/control/start` - Start orchestration
- `POST /api/v1/control/stop` - Stop orchestration

API documentation: `http://localhost:8000/docs`

## Docker Setup

### Dockerfile
- **Multi-stage build**: Builder stage installs dependencies, production stage runs minimal image
- **uv package manager**: Fast dependency installation
- **Python 3.12 slim**: Optimized base image
- **4 workers**: Production uvicorn configuration

### docker-compose.yml
- **Host network mode**: Direct access to Edge (port 8001) and AI (port 8080) services
- **Health checks**: Automated service monitoring
- **Auto-restart**: Unless manually stopped

## Project Structure

```
├── src/scheduler/
│   ├── main.py              # FastAPI app & lifespan
│   ├── config.py            # Settings management
│   ├── api/
│   │   ├── routes.py        # API endpoints
│   │   └── models.py        # Request/response models
│   ├── core/
│   │   ├── state_machine.py    # State logic
│   │   ├── polling_service.py  # Sensor polling
│   │   ├── ai_client.py        # AI integration
│   │   └── orchestration.py    # Main coordinator
│   └── utils/
│       └── csv_logger.py    # Event logging
├── tests/                   # Test suite
├── Dockerfile               # Multi-stage build
├── docker-compose.yml       # Host network deployment
└── pyproject.toml          # Dependencies
```

## Testing

```bash
# Run all tests
uv run pytest -v

# With coverage
uv run pytest --cov=src --cov-report=term-missing

# Specific test file
uv run pytest tests/test_state_machine.py -v

# Code quality
uv run ruff check src/

# Code format
uv run ruff format
```