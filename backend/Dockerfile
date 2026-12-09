FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TIKTOKEN_CACHE_DIR=/app/.tiktoken

WORKDIR /app

COPY requirements.txt .
# Bake the tokenizer into the image; otherwise tiktoken downloads it on first use.
RUN pip install -r requirements.txt \
    && python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"

COPY . .
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p storage/uploads \
    && chmod +x docker-entrypoint.sh \
    && chown -R appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=4)"

ENTRYPOINT ["./docker-entrypoint.sh"]
# One worker: ingestion runs as in-process background tasks (see README trade-offs).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
