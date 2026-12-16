# HeatVision AI backend (FastAPI). Build from the repository root:
#   docker build -f backend/Dockerfile -t heatvision-backend .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    APP_ENV=production

WORKDIR /app/backend
RUN useradd --create-home --uid 10001 heatvision

COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/app ./app
# Generated PDFs live here; mount a persistent volume on it in production.
RUN mkdir -p outputs/reports && chown -R heatvision:heatvision outputs

USER heatvision
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# ONE worker: rate limits and the report render thread are per process (see DEPLOYMENT.md).
# --no-proxy-headers: X-Forwarded-For is handled by app/security.py (TRUSTED_PROXIES) only.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-proxy-headers"]
