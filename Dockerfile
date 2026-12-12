FROM python:3.11-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.9.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

FROM python:3.11-slim
WORKDIR /app
RUN useradd --create-home appuser
COPY --from=build /app/.venv /app/.venv
COPY src ./src
COPY tests ./tests
ENV PATH="/app/.venv/bin:$PATH" FASTEMBED_CACHE_PATH=/home/appuser/models
USER appuser
RUN python -c "from src.cache.semantic_cache import embed; embed('warm up')"
CMD ["uvicorn","src.main:app","--host","0.0.0.0","--port","8000"]
