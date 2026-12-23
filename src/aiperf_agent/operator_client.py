"""Async client for the AIPerf Operator Results API."""

from __future__ import annotations

from typing import Any

import httpx


class OperatorClient:
    """Submit and monitor AIPerfJob resources through the Operator API."""

    def __init__(self, base_url: str, token: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=httpx.Timeout(30.0),
        )

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()

    async def create_job(self, manifest: dict[str, Any]) -> dict[str, Any]:
        """Create an AIPerfJob through the mutating route."""
        response = await self._client.post("/api/v1/jobs", json={"manifest": manifest})
        response.raise_for_status()
        return response.json()

    async def get_job(self, namespace: str, name: str) -> dict[str, Any]:
        """Fetch a job and its live status."""
        response = await self._client.get(f"/api/v1/jobs/{namespace}/{name}")
        response.raise_for_status()
        return response.json()

    async def cancel_job(self, namespace: str, name: str) -> dict[str, Any]:
        """Request asynchronous cancellation of a job."""
        response = await self._client.post(f"/api/v1/jobs/{namespace}/{name}/cancel")
        response.raise_for_status()
        return response.json()

    async def get_results(self, namespace: str, name: str) -> dict[str, Any]:
        """Fetch the aggregate summary and stored run list."""
        summary_response = await self._client.get(f"/api/v1/analytics/summary/{namespace}/{name}")
        runs_response = await self._client.get(f"/api/v1/results/{namespace}/{name}/runs")
        if summary_response.status_code == 404:
            summary: dict[str, Any] | None = None
        else:
            summary_response.raise_for_status()
            summary = summary_response.json()
        if runs_response.status_code == 404:
            runs: dict[str, Any] = {"runs": []}
        else:
            runs_response.raise_for_status()
            runs = runs_response.json()
        return {"summary": summary, "runs": runs}
