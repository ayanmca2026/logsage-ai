# Root Dockerfile configured for Hugging Face Spaces (Docker SDK, port 7860, UID 1000)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app:/app/backend \
    HOME=/home/user \
    HF_HOME=/home/user/.cache/huggingface \
    PORT=7860

RUN useradd -m -u 1000 user

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

COPY --chown=user:user backend /app/backend
COPY --chown=user:user ml /app/ml

RUN mkdir -p /app/backend/storage/uploads /app/backend/storage/reports /app/backend/storage/faiss_index /home/user/.cache/huggingface \
    && chown -R user:user /app/backend/storage /home/user

USER user
WORKDIR /app/backend

EXPOSE 7860

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
