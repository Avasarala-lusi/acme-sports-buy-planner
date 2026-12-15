# Web app
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# API, with the plan already calculated so the server starts quickly
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements-serve.txt requirements-lock.txt ./
# xgboost pulls in GPU libraries the server does not need
RUN pip install --no-cache-dir -r requirements-serve.txt -c requirements-lock.txt \
 && pip install --no-cache-dir --no-deps "$(grep '^xgboost==' requirements-lock.txt)"
COPY config/ config/
COPY data/ data/
COPY engine/ engine/
COPY scripts/ scripts/
COPY api/demo.py api/demo.py
# Cached results are tied to file times, so fix them to a whole second before calculating
RUN find data engine config -type f -exec touch -d "2026-01-01T00:00:00Z" {} + \
 && mkdir -p outputs && python scripts/prepare_demo.py
COPY sim/ sim/
COPY agent/ agent/
COPY api/ api/
COPY --from=web /web/dist frontend/dist
RUN useradd --system app
USER app
ENV DEMO_MODE=1 PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
