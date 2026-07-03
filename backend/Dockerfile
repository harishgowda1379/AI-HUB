FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml README.md ./
COPY backend/src backend/src
COPY backend/alembic backend/alembic
COPY backend/alembic.ini backend/alembic.ini
COPY config config

RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "ai_hub_agent.main:app", "--host", "0.0.0.0", "--port", "8000"]

