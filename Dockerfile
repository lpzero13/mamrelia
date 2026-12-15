FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    TZ=Europe/Berlin \
    MAMRELIA_HOME=/data \
    MAMRELIA_BACKUPS=/backups \
    MAMRELIA_HOST=0.0.0.0 \
    MAMRELIA_DEMO=0

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY manage.py start.py ./
COPY mamrelia ./mamrelia
COPY ledger ./ledger
COPY templates ./templates
COPY static ./static

RUN useradd --create-home --uid 1000 mamrelia \
    && mkdir -p /data /backups \
    && chown -R mamrelia:mamrelia /app /data /backups

USER mamrelia

EXPOSE 8741

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8741/static/icons/flower-2.svg', timeout=3)" || exit 1

CMD ["python", "start.py", "--no-browser", "--port", "8741"]
