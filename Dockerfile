
ARG PYTHON_VERSION=3.14
# Stage 1: Build image
FROM python:${PYTHON_VERSION}-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    VENV_PATH=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_CACHE_DIR=/root/.cache/uv

WORKDIR /app

# Bring in uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Copy only dependency manifest first for better layer caching
COPY pyproject.toml uv.lock ./

# Install dependencies into a virtual env
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project \
    --python /usr/local/bin/python --venv "${VENV_PATH}"

# Copy application code and install the project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev \
    --python /usr/local/bin/python --venv "${VENV_PATH}"

# Stage 2: Runtime image
FROM python:${PYTHON_VERSION}-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VENV_PATH=/opt/venv \
    PATH="/opt/venv/bin:${PATH}"

# Create non-root user/group
ARG APP_USER=arkuser
ARG APP_GROUP=arkgroup
ARG APP_UID=10001
ARG APP_GID=10001

RUN groupadd -g "${APP_GID}" "${APP_GROUP}" \
 && useradd  -m -u "${APP_UID}" -g "${APP_GID}" -s /usr/sbin/nologin "${APP_USER}"

WORKDIR /app

# Bring in Python deps built in the builder stage
COPY --from=builder --chown=${APP_USER}:${APP_GROUP} "${VENV_PATH}" "${VENV_PATH}"

# Copy application code
COPY --from=builder --chown=${APP_USER}:${APP_GROUP} /app /app

USER ${APP_USER}

# Default command
CMD ["python", "-m", "ark_scraper_collector.main"]
