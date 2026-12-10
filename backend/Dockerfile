# syntax=docker/dockerfile:1

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    EMOTION_MODEL_DIR=/app/models/emotion

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Download the model at build time instead of committing 300+ MB to Git.
COPY scripts/download_model.py ./scripts/download_model.py
ARG EMOTION_MODEL_ID=j-hartmann/emotion-english-distilroberta-base
ARG EMOTION_MODEL_REVISION=main
RUN EMOTION_MODEL_ID="${EMOTION_MODEL_ID}" \
    EMOTION_MODEL_REVISION="${EMOTION_MODEL_REVISION}" \
    python scripts/download_model.py

COPY . .

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
