"""Kubernetes-safe names for benchmark jobs and Secrets."""

from __future__ import annotations

import re
import uuid

_NAME_RE = re.compile(r"[^a-z0-9-]+")


def build_job_name(prefix: str | None, model: str) -> str:
    """Build a unique RFC 1123-compatible AIPerfJob name."""
    base = prefix or model.rsplit("/", maxsplit=1)[-1]
    base = _NAME_RE.sub("-", base.lower()).strip("-") or "benchmark"
    suffix = uuid.uuid4().hex[:10]
    return f"{base[:52].rstrip('-')}-{suffix}"


def build_secret_name(prefix: str, job_name: str) -> str:
    """Build a unique Secret name bounded to Kubernetes' 63-character limit."""
    base = _NAME_RE.sub("-", prefix.lower()).strip("-") or "aiperf-agent"
    value = f"{base}-{job_name}-api-key"
    return value[:63].rstrip("-")
