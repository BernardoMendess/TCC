FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Dependências enxutas da API (sem pandas/feedparser/pytest)
COPY api/requirements.txt /app/api/requirements.txt
RUN pip install --no-cache-dir -r /app/api/requirements.txt

# Fonte única da verdade: templates `.rq` do Bloco 3, config central e pacote da API
COPY etl/__init__.py /app/etl/__init__.py
COPY etl/config.py /app/etl/config.py
COPY queries/__init__.py /app/queries/__init__.py
COPY queries/templates.py /app/queries/templates.py
COPY queries/*.rq /app/queries/
COPY api /app/api

RUN useradd --create-home --shell /bin/sh appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
