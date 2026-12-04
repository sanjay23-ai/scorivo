# The Scorivo API. Set DATABASE_URL (Postgres) and, when GitHub Actions runs the pipeline, SCHEDULER=off.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# One worker: one scheduler, and the in-memory caches are shared.
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
