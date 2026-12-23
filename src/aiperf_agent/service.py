"""Application service coordinating Kubernetes and AIPerf APIs."""

from __future__ import annotations

import logging
from typing import Any

from aiperf_agent.config import Settings
from aiperf_agent.kubernetes import KubernetesSecretManager
from aiperf_agent.manifest import build_manifest
from aiperf_agent.models import BenchmarkRequest, JobReference
from aiperf_agent.naming import build_job_name, build_secret_name
from aiperf_agent.operator_client import OperatorClient

logger = logging.getLogger(__name__)


class BenchmarkService:
    """Create, inspect, cancel, and collect AIPerf benchmark jobs."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._secrets = KubernetesSecretManager()
        self._operator = OperatorClient(
            settings.operator_base_url,
            settings.operator_token.get_secret_value(),
        )

    async def start(self) -> None:
        """Initialize Kubernetes clients."""
        await self._secrets.start()

    async def close(self) -> None:
        """Close Kubernetes and HTTP clients."""
        await self._operator.close()
        await self._secrets.close()

    async def submit(self, request: BenchmarkRequest) -> JobReference:
        """Create a Secret and submit the corresponding AIPerfJob."""
        job_name = build_job_name(request.name, request.model)
        secret_name = build_secret_name(self._settings.secret_name_prefix, job_name)
        manifest = build_manifest(
            request,
            settings=self._settings,
            job_name=job_name,
            secret_name=secret_name,
        )
        await self._secrets.create_secret(
            self._settings.benchmark_namespace,
            secret_name,
            request.api_key.get_secret_value(),
        )
        try:
            created = await self._operator.create_job(manifest)
        except Exception:
            await self._secrets.delete_secret(
                self._settings.benchmark_namespace,
                secret_name,
            )
            raise
        uid = created.get("uid")
        if uid:
            try:
                await self._secrets.attach_owner_reference(
                    self._settings.benchmark_namespace,
                    secret_name,
                    job_name,
                    str(uid),
                )
            except Exception:
                logger.warning(
                    "Could not attach owner reference to Secret %s. "
                    "The job was created and the Secret must be cleaned up separately.",
                    secret_name,
                    exc_info=True,
                )
        return JobReference(
            job_id=job_name,
            namespace=self._settings.benchmark_namespace,
            secret_name=secret_name,
        )

    async def status(self, job_id: str) -> dict[str, Any]:
        """Return current job status."""
        return await self._operator.get_job(self._settings.benchmark_namespace, job_id)

    async def cancel(self, job_id: str) -> dict[str, Any]:
        """Request job cancellation."""
        return await self._operator.cancel_job(self._settings.benchmark_namespace, job_id)

    async def results(self, job_id: str) -> dict[str, Any]:
        """Return aggregate metrics and stored result epochs."""
        return await self._operator.get_results(self._settings.benchmark_namespace, job_id)
