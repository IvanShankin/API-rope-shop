# --- 1. Общая база (одинаковые Python и рабочие библиотеки) ---
FROM python:3.13.7 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# --- 2. Этап для CI и локальных тестов ---
FROM base AS test

COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .


# --- 3. Финальный этап для продакшена (последний = выбирается по умолчанию) ---
FROM base AS prod

RUN useradd --create-home --shell /usr/sbin/nologin appuser

COPY --chown=root:appuser alembic.ini .
COPY --chown=root:appuser src ./src
COPY --chown=root:appuser locales ./locales

# Writable only for uploaded/generated media; code stays read-only to appuser
RUN mkdir -p /app/media && chown appuser:appuser /app/media && chmod 755 /app

USER appuser

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8018/settings/public', timeout=3)" || exit 1