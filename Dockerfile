# Runs the whole pipeline in a container, so it works the same on any machine.
#   docker build -t grid-carbon .
#   docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" grid-carbon

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first, so Docker can reuse this layer when only the code changes
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-dev

COPY . .

CMD ["uv", "run", "--no-dev", "python", "run_pipeline.py"]
