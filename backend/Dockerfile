# Backend image for hosts that build from a Dockerfile (Hugging Face Spaces, Render, Fly...).
# Not built locally (no Docker on the dev machine): the first build happens on the host.
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 \
    FASTEMBED_CACHE_PATH=/app/.fastembed_cache

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# download the two embedding models at build time so the first request is not slow
RUN python -c "from fastembed import TextEmbedding, SparseTextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5'); SparseTextEmbedding('Qdrant/bm25')"

COPY app ./app
COPY migrations ./migrations

RUN useradd -m appuser && chown -R appuser /app
USER appuser

# Hugging Face Spaces use 7860; Render and Fly pass PORT
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-7860}"]
