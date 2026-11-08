FROM python:3.13-slim

RUN pip install --no-cache-dir "uv>=0.9,<0.10"

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/tmp/uv-cache \
    PATH="/opt/venv/bin:$PATH" \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-install-project && chmod -R a+rX /opt/venv && rm -rf /tmp/uv-cache
COPY . .
EXPOSE 8080
