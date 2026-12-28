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

RUN useradd --create-home --shell /bin/bash appuser

COPY --chown=appuser:appuser alembic.ini .
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser locales ./locales

# Нужны права на /app, чтобы PathsConfig.build() мог создать /app/media
RUN mkdir -p /app/media && chown appuser:appuser /app /app/media

USER appuser