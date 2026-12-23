"""MCP HTTP server for AIPerf benchmark orchestration."""

from __future__ import annotations

import hmac
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from pydantic import SecretStr
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from aiperf_agent.config import Settings, get_settings
from aiperf_agent.models import BenchmarkRequest
from aiperf_agent.service import BenchmarkService

logger = logging.getLogger(__name__)


class BearerTokenMiddleware(BaseHTTPMiddleware):
    """Protect the MCP endpoint with a shared bearer token when configured."""

    def __init__(self, app: Any, token: SecretStr | None) -> None:
        super().__init__(app)
        self._token = token.get_secret_value() if token else None

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        if self._token is None or request.url.path == "/healthz":
            return await call_next(request)
        header = request.headers.get("authorization", "")
        scheme, _, value = header.partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(value, self._token):
            return JSONResponse({"detail": "invalid bearer token"}, status_code=401)
        return await call_next(request)


def create_mcp(settings: Settings, service: BenchmarkService) -> FastMCP:
    """Create the MCP server and register benchmark tools."""
    mcp = FastMCP(
        name="aiperf-agent",
        instructions=(
            "Submit and monitor AIPerf Kubernetes benchmarks. "
            "Use submit_benchmark only after collecting model, endpoint URL, and API key. "
            "Never include an API key in a response."
        ),
        host=settings.host,
        port=settings.port,
        streamable_http_path="/mcp",
        stateless_http=True,
    )

    @mcp.tool()
    async def submit_benchmark(
        model: str,
        url: str,
        api_key: str,
        request_rate: float = 166.6667,
        concurrency: int = 1000,
        duration_seconds: float = 300.0,
        grace_period_seconds: float = 30.0,
        input_tokens: int = 128,
        output_tokens: int = 64,
        workers: int = 32,
        workers_per_pod: int | None = None,
        request_timeout_seconds: float = 30.0,
        name: str | None = None,
    ) -> dict[str, Any]:
        """Create a benchmark job for an OpenAI-compatible streaming chat endpoint.

        The API key is stored in a per-job Kubernetes Secret and is never returned.
        The constant-rate phase uses concurrency as its in-flight cap.
        """
        request = BenchmarkRequest(
            model=model,
            url=url,
            api_key=SecretStr(api_key),
            request_rate=request_rate,
            concurrency=concurrency,
            duration_seconds=duration_seconds,
            grace_period_seconds=grace_period_seconds,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            workers=workers,
            workers_per_pod=workers_per_pod,
            request_timeout_seconds=request_timeout_seconds,
            name=name,
        )
        reference = await service.submit(request)
        return reference.model_dump()

    @mcp.tool()
    async def get_benchmark_status(job_id: str) -> dict[str, Any]:
        """Get live phase, worker, and progress information for a benchmark job."""
        return await service.status(job_id)

    @mcp.tool()
    async def cancel_benchmark(job_id: str) -> dict[str, Any]:
        """Request asynchronous cancellation of a running benchmark job."""
        return await service.cancel(job_id)

    @mcp.tool()
    async def get_benchmark_results(job_id: str) -> dict[str, Any]:
        """Get aggregate benchmark metrics and stored result epochs."""
        return await service.results(job_id)

    return mcp


def create_app(settings: Settings | None = None) -> Any:
    """Build the Streamable HTTP ASGI application."""
    resolved = settings or get_settings()
    service = BenchmarkService(resolved)
    mcp = create_mcp(resolved, service)
    app = mcp.streamable_http_app()
    app.add_middleware(BearerTokenMiddleware, token=resolved.mcp_auth_token)

    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    app.routes.append(Route("/healthz", endpoint=healthz, methods=["GET"]))

    @asynccontextmanager
    async def lifespan(_app: Any):
        async with AsyncExitStack() as stack:
            await service.start()
            stack.push_async_callback(service.close)
            await stack.enter_async_context(mcp.session_manager.run())
            yield

    app.router.lifespan_context = lifespan
    return app


def main() -> None:
    """Run the MCP Streamable HTTP server."""
    settings = get_settings()
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")
