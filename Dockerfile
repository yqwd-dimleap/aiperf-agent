FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY src ./src

ENV PYTHONUNBUFFERED=1
ENV AIPERF_AGENT_HOST=0.0.0.0
ENV AIPERF_AGENT_PORT=8000

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "aiperf-agent"]
