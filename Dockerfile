# 1. Build the web app
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. The API, which also serves the built web app
FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY main.py serve.py ./
COPY app/ app/
COPY evaluation/ evaluation/
COPY --from=web /web/dist frontend/dist
RUN python -c "from app.ml.classifier import document_classifier; document_classifier.train()" \
    && useradd --system appuser && chown -R appuser data
USER appuser
# One worker: background indexing runs inside this process
CMD ["sh", "-c", "uvicorn serve:app --host 0.0.0.0 --port ${PORT:-8000}"]
