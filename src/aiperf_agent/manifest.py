"""Build AIPerfJob manifests from validated user parameters."""

from __future__ import annotations

from typing import Any

from aiperf_agent.config import Settings
from aiperf_agent.models import BenchmarkRequest

REDACTED = "<redacted>"


def _resolve_workers_per_pod(
    workers: int,
    requested: int | None,
    default: int,
) -> int:
    """Choose a pod packing value that can represent the worker total."""
    if requested is not None:
        if workers % requested != 0:
            raise ValueError(f"workers={workers} must be a multiple of workers_per_pod={requested}")
        return requested
    if workers % default == 0:
        return default
    for candidate in range(min(default, workers), 0, -1):
        if workers % candidate == 0:
            return candidate
    return 1


def build_manifest(
    request: BenchmarkRequest,
    *,
    settings: Settings,
    job_name: str,
    secret_name: str,
) -> dict[str, Any]:
    """Build a CRD manifest compatible with the AIPerf Operator API."""
    workers = request.workers or settings.default_workers
    workers_per_pod = _resolve_workers_per_pod(
        workers,
        request.workers_per_pod,
        settings.default_workers_per_pod,
    )
    if workers > settings.max_workers:
        raise ValueError(f"workers must be <= {settings.max_workers}")
    if request.concurrency > settings.max_concurrency:
        raise ValueError(f"concurrency must be <= {settings.max_concurrency}")
    if request.request_rate > settings.max_request_rate:
        raise ValueError(f"request_rate must be <= {settings.max_request_rate}")
    return {
        "apiVersion": "aiperf.nvidia.com/v1alpha1",
        "kind": "AIPerfJob",
        "metadata": {
            "name": job_name,
            "namespace": settings.benchmark_namespace,
            "labels": {
                "app.kubernetes.io/managed-by": "aiperf-agent",
                "aiperf-agent/job": job_name,
            },
        },
        "spec": {
            "benchmark": {
                "model": request.model,
                "tokenizer": {"name": request.tokenizer},
                "endpoint": {
                    "urls": [request.url],
                    "type": "chat",
                    "streaming": request.streaming,
                    "apiKey": REDACTED,
                    "timeout": request.request_timeout_seconds,
                    "useServerTokenCount": request.use_server_token_count,
                },
                "dataset": {
                    "type": "synthetic",
                    "prompts": {
                        "isl": request.input_tokens,
                        "osl": request.output_tokens,
                    },
                },
                "phases": [
                    {
                        "name": "profiling",
                        "kind": "profiling",
                        "type": "constant",
                        "rate": request.request_rate,
                        "concurrency": request.concurrency,
                        "duration": request.duration_seconds,
                        "gracePeriod": request.grace_period_seconds,
                    }
                ],
                "runtime": {
                    "workers": workers,
                    "workersPerPod": workers_per_pod,
                    "ui": "none",
                },
                "artifacts": {
                    "records": ["jsonl"],
                    "trace": request.export_http_trace,
                    "prefix": request.export_prefix,
                },
            },
            "podTemplate": {
                "env": [
                    {
                        "name": "AIPERF_INJECTED_API_KEY",
                        "valueFrom": {
                            "secretKeyRef": {
                                "name": secret_name,
                                "key": "key",
                            }
                        },
                    }
                ]
            },
        },
    }
