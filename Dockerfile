FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    DATA_DIR=/app/data

WORKDIR /app

RUN groupadd --gid 1000 tracer \
    && useradd --uid 1000 --gid 1000 --create-home tracer \
    && mkdir -p /app/data \
    && chown -R tracer:tracer /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=tracer:tracer app ./app
COPY --chown=tracer:tracer static ./static
COPY --chown=tracer:tracer main.py .

USER tracer

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/healthz').read()"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
