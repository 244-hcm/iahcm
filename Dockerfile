FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HCM1_HOST=0.0.0.0 \
    HCM1_PORT=8000 \
    HCM1_AUTH_REQUIRED=1 \
    HCM1_DATABASE=/data/hcm1.db

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY static ./static

RUN python -m pip install --no-cache-dir --upgrade pip && \
    python -m pip install --no-cache-dir .

RUN mkdir -p /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"

CMD ["python", "-m", "hcm1"]
