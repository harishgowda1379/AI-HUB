# AI Hub Agent

AI Hub Agent is a provider-agnostic orchestration platform built around a
modular, event-driven backend and a minimal React frontend shell.

This repository currently contains:

- Module 1: project foundation
- Module 1.1: core architecture upgrade
- Module 1.2: task engine
- Module 2: desktop command engine
- Module 2.1: perception engine
- Module 3: workflow runtime
- Module 4: intelligence provider framework

## What is included

- FastAPI application factory
- Environment-based configuration
- Structured logging
- Global exception handling
- Health endpoint
- Dependency injection scaffolding
- WebSocket scaffolding
- SQLite database wiring
- Alembic migration setup
- Middleware registration
- CORS configuration
- Request logging
- Startup and shutdown lifecycle hooks
- Event bus, state manager, plugin SDK, memory abstraction, service registry,
  task engine, desktop command engine, perception engine, and workflow runtime
- React + TypeScript + Vite frontend shell
- Pytest and Vitest coverage for the foundation layer
- Ruff, Black, isort, EditorConfig, and git ignore rules
- Dockerfiles and docker-compose

## Architecture Docs

- [Architecture Overview](docs/architecture.md)
- [Task Engine](docs/task-engine.md)
- [Desktop Command Engine](docs/desktop-engine.md)
- [Perception Engine](docs/perception-engine.md)
- [Workflow Runtime](docs/workflow-runtime.md)
- [Intelligence Provider Framework](docs/provider-framework.md)

## Folder Structure

```text
.
|-- backend/
|   |-- alembic/
|   |-- src/ai_hub_agent/app/
|   |   |-- api/
|   |   |-- approval/
|   |   |-- automation/
|   |   |-- core/
|   |   |-- database/
|   |   |-- desktop/
|   |   |-- events/
|   |   |-- memory/
|   |   |-- providers/
|   |   |-- perception/
|   |   |-- workflow/
|   |   |-- models/
|   |   |-- plugins/
|   |   |-- schemas/
|   |   |-- screen/
|   |   |-- services/
|   |   |-- state/
|   |   |-- tasks/
|   |   |-- websocket/
|   |   `-- workflow/
|   `-- tests/
|-- config/
|-- data/
|-- docs/
|-- frontend/
|-- scripts/
|-- pyproject.toml
|-- docker-compose.yml
`-- README.md
```

## Installation

### Backend

1. Install Python 3.12 or newer.
2. Create and activate a virtual environment.
3. Install backend dependencies:

```bash
pip install -e ".[dev]"
```

### Frontend

1. Install Node.js 20 or newer.
2. Install frontend dependencies:

```bash
cd frontend
npm install
```

## Development

### Backend

```bash
uvicorn ai_hub_agent.main:app --reload
```

### Frontend

```bash
cd frontend
npm run dev
```

## Running the Backend

```bash
uvicorn ai_hub_agent.main:app --host 127.0.0.1 --port 8000
```

Health endpoint:

```text
GET http://127.0.0.1:8000/health
```

Perception verification endpoints:

- `GET /system`
- `GET /window`
- `GET /clipboard`
- `GET /mouse`
- `GET /processes`
- `GET /screenshot`

## Running the Frontend

```bash
cd frontend
npm run dev -- --host 127.0.0.1
```

## Running Tests

### Backend

```bash
pytest
```

### Frontend

```bash
cd frontend
npm test
```

## Docker

```bash
docker compose up --build
```

## Notes

- The backend remains free of business APIs.
- The new architecture layers are intentionally generic so future modules can
  plug in without refactoring the core.
