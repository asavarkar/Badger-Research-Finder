FROM python:3.12-slim

# Copy the uv program out of its official image
COPY --from=ghcr.io/astral-sh/uv:0.11.28 /uv /usr/local/bin/uv

WORKDIR /app

# Install libraries before copying our code. Docker reuses saved steps whose
# inputs haven't changed, so editing code won't reinstall every library.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN uv sync --locked --no-dev

# Run as a normal user, not the all-powerful "root" user
RUN useradd --create-home app
USER app

EXPOSE 8000
# 0.0.0.0 = accept connections from outside this container, not just from itself
CMD ["/app/.venv/bin/uvicorn", "brf.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
