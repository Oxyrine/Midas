FROM node:24-slim AS page
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
COPY data/lines.json /app/data/lines.json
COPY data/languages/ /app/data/languages/
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY engine/ engine/
COPY sarvam/ sarvam/
COPY api/ api/
COPY data/ data/
COPY recordings/ recordings/
COPY --from=page /app/web/dist web/dist
RUN useradd --no-create-home midas && chown -R midas recordings
USER midas
# One worker: calls live in memory. No access log: a call's id is in its address.
CMD ["sh", "-c", "exec .venv/bin/uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log"]
