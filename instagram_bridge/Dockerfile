# Stage 1: Build static React Ingress UI
FROM --platform=$BUILDPLATFORM node:22-alpine AS frontend-builder
WORKDIR /ui
COPY instagram_bridge/frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY instagram_bridge/frontend/ ./
RUN npm run build

# Stage 2: Lightweight Python 3.12 runtime
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/data \
    STATIC_DIR=/app/static \
    PORT=8785

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*

COPY instagram_bridge/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY instagram_bridge/backend/app/ /app/app/
COPY --from=frontend-builder /ui/dist /app/static
COPY instagram_bridge/run.sh /run.sh
RUN chmod +x /run.sh && mkdir -p /data /data/media

EXPOSE 8785
CMD ["/run.sh"]
