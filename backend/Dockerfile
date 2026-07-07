# Build context = repo root (see docker-compose.yml) so we can bundle the
# `ingestion` package alongside the backend `app` package.
FROM python:3.11-slim

# ffmpeg/ffprobe are required by the ingestion pipeline.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# Application code + ingestion helpers, then install.
COPY backend/pyproject.toml /app/pyproject.toml
COPY backend/app /app/app
COPY ingestion /app/ingestion
RUN pip install --no-cache-dir -e .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
