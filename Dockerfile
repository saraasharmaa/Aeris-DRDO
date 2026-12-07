FROM node:20-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt
COPY backend ./backend
COPY docs ./docs
COPY README.md ARCHITECTURE.md CLAUDE.md IMPLEMENTATION_LOG.md ./
COPY --from=ui /ui/dist ./frontend/dist
ENV PYTHONPATH=/app/backend AERIS_ARTIFACTS_DIR=/var/data AERIS_DB=/var/data/aeris.sqlite \
    AERIS_MLFLOW_URI=sqlite:////var/data/mlflow.db
RUN mkdir -p /var/data
CMD ["sh", "-c", "uvicorn aeris.api.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
