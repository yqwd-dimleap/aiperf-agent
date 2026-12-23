"""Configuration for the AIPerf MCP server."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="AIPERF_AGENT_",
        env_file=".env",
        extra="ignore",
    )

    operator_base_url: str = Field(
        default="http://aiperf-operator.aiperf-system:8081",
        description="Base URL of the AIPerf Operator results server.",
    )
    operator_token: SecretStr = Field(
        description="Bearer token for AIPerf mutating routes.",
    )
    benchmark_namespace: str = Field(
        default="aiperf-system",
        description="Namespace where AIPerfJob resources and temporary Secrets are created.",
    )
    mcp_auth_token: SecretStr | None = Field(
        default=None,
        description="Optional bearer token required by the MCP HTTP endpoint.",
    )
    host: str = Field(
        default="0.0.0.0",
        description="HTTP bind host.",
    )
    port: int = Field(
        default=8000,
        ge=1,
        le=65535,
        description="HTTP bind port.",
    )
    default_workers: int = Field(
        default=32,
        ge=1,
        description="Default total AIPerf workers.",
    )
    default_workers_per_pod: int = Field(
        default=8,
        ge=1,
        description="Default worker containers packed into each benchmark pod.",
    )
    max_workers: int = Field(
        default=256,
        ge=1,
        description="Maximum total workers accepted from a user request.",
    )
    max_concurrency: int = Field(
        default=10000,
        ge=1,
        description="Maximum concurrency accepted from a user request.",
    )
    max_request_rate: float = Field(
        default=10000.0,
        gt=0,
        description="Maximum request rate accepted from a user request.",
    )
    default_request_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        description="Default endpoint request timeout in seconds.",
    )
    secret_name_prefix: str = Field(
        default="aiperf-agent",
        description="Prefix used for per-job Kubernetes Secret names.",
    )

    @field_validator("operator_base_url")
    @classmethod
    def strip_operator_url(cls, value: str) -> str:
        """Normalize the operator URL for path joining."""
        return value.rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return Settings()
