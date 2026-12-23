"""Request models used by the MCP tools."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class BenchmarkRequest(BaseModel):
    """User-supplied parameters for one benchmark job."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(
        min_length=1, max_length=256, description="Model name sent to the inference endpoint."
    )
    url: str = Field(min_length=1, max_length=2048, description="Inference endpoint base URL.")
    api_key: SecretStr = Field(description="API key used by benchmark workers.")
    request_rate: float = Field(default=166.6667, gt=0, description="Target requests per second.")
    concurrency: int = Field(default=1000, ge=1, description="Maximum concurrent sessions.")
    duration_seconds: float = Field(
        default=300.0, gt=0, description="Profiling duration in seconds."
    )
    grace_period_seconds: float = Field(
        default=30.0, ge=0, description="Grace period after profiling duration."
    )
    input_tokens: int = Field(default=128, ge=1, description="Synthetic input token target.")
    output_tokens: int = Field(default=64, ge=1, description="Synthetic output token target.")
    workers: int | None = Field(default=None, ge=1, description="Total AIPerf workers.")
    workers_per_pod: int | None = Field(
        default=None, ge=1, description="Worker containers per Kubernetes pod."
    )
    request_timeout_seconds: float = Field(
        default=30.0, gt=0, description="Per-request timeout in seconds."
    )
    streaming: bool = Field(
        default=True, description="Whether the endpoint uses streaming responses."
    )
    use_server_token_count: bool = Field(
        default=True, description="Use server-reported token counts."
    )
    tokenizer: str = Field(
        default="builtin", min_length=1, description="Tokenizer name or builtin tokenizer."
    )
    export_http_trace: bool = Field(
        default=True, description="Export HTTP transport trace records."
    )
    export_prefix: str = Field(
        default="profile_export",
        min_length=1,
        max_length=64,
        description="Artifact filename prefix.",
    )
    name: str | None = Field(
        default=None, max_length=63, description="Optional Kubernetes-safe job name prefix."
    )

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        """Require an HTTP(S) endpoint URL."""
        if not value.startswith(("http://", "https://")):
            raise ValueError("url must start with http:// or https://")
        return value.rstrip("/")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        """Reject whitespace in the optional Kubernetes job name prefix."""
        if value is not None and (
            not value
            or any(char not in "abcdefghijklmnopqrstuvwxyz0123456789-" for char in value.lower())
        ):
            raise ValueError("name may contain only letters, numbers, and hyphens")
        return value.lower() if value else value


class JobReference(BaseModel):
    """Reference returned after creating a benchmark."""

    job_id: str = Field(description="AIPerfJob name.")
    namespace: str = Field(description="Kubernetes namespace.")
    secret_name: str = Field(description="Temporary Secret name managed by the agent.")
    status: Literal["Queued"] = Field(default="Queued", description="Initial job status.")
