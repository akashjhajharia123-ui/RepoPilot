FROM python:3.12-slim AS base

RUN groupadd -r repopilot && useradd -r -g repopilot repopilot
WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
COPY alembic.ini ./
RUN pip install --no-cache-dir . && pip install --no-cache-dir gitpython anthropic docker

RUN mkdir -p /app/data && chown -R repopilot:repopilot /app
USER repopilot

ENV STORAGE_ROOT=/app/data
ENV DATABASE_URL=sqlite:////app/data/repopilot.db

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
