# La misma imagen para Render, Oracle y el PC, en x86 y Arm (ADR-008).
FROM python:3.15-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-build --no-install-project
COPY src ./src

RUN useradd --system --no-create-home rag
USER rag

ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src PYTHONUNBUFFERED=1 RAG_HOST=0.0.0.0
EXPOSE 8000
ENTRYPOINT ["python", "-m", "rag"]
