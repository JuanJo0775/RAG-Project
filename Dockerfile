# La misma imagen para Render, Oracle y el PC, en x86 y Arm (ADR-008).
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
COPY --from=rclone/rclone:1.76.0 /usr/local/bin/rclone /usr/local/bin/rclone

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
# Nada se compila, salvo pyaes (de Telethon), que no publica paquete armado; va con su huella.
RUN uv sync --locked --no-dev --no-build --no-install-project --no-install-package pyaes \
    && uv sync --locked --no-dev --no-install-project --inexact
COPY src ./src

# El grupo 1000 es el que puede leer los archivos secretos de Render.
RUN groupadd --gid 1000 secretos && useradd --system --no-create-home --groups secretos rag
USER rag

ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src PYTHONUNBUFFERED=1 RAG_HOST=0.0.0.0 \
    RCLONE_CACHE_DIR=/tmp/rclone
EXPOSE 8000
ENTRYPOINT ["python", "-m", "rag"]
