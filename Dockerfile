# UKG Extracts Console — console + pipeline in one image.
# Built with podman or docker: podman build -t ukg-console .
FROM python:3.14-slim

# uv pinned to the same minor as the host that resolved uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.12.6 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first so code changes don't bust the layer cache.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

# Self-hosted Perspective viewer assets (pinned npm tarballs; stdlib only —
# the slim image has no curl/bash).
RUN python scripts/fetch_perspective_assets.py

# Console state (tenants, secrets, run logs, metrics DBs) and the extracts
# bucket are expected as mounts at these paths — see compose.yaml.
ENV CONSOLE_HOST=0.0.0.0 \
    CONSOLE_PORT=8000
EXPOSE 8000

# The app refuses to boot without Clerk credentials in the environment
# (CLERK_SECRET_KEY at minimum — see auth.boot_check); compose provides them
# via console/clerk.env.
CMD ["/app/.venv/bin/python", "-m", "console"]
