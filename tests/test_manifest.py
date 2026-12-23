from pydantic import SecretStr

from aiperf_agent.config import Settings
from aiperf_agent.manifest import build_manifest
from aiperf_agent.models import BenchmarkRequest


def test_build_manifest_uses_secret_backed_api_key() -> None:
    settings = Settings(
        operator_token=SecretStr("operator-token"),
        benchmark_namespace="aiperf-system",
    )
    request = BenchmarkRequest(
        model="deepseek-v4.1-flash-1214",
        url="https://aigw.bce.baidu.com",
        api_key=SecretStr("sk-secret"),
    )

    manifest = build_manifest(
        request,
        settings=settings,
        job_name="deepseek-test-abc123",
        secret_name="aiperf-agent-deepseek-test-abc123-api-key",
    )

    benchmark = manifest["spec"]["benchmark"]
    assert benchmark["endpoint"]["urls"] == ["https://aigw.bce.baidu.com"]
    assert benchmark["endpoint"]["apiKey"] == "<redacted>"
    assert benchmark["phases"][0]["concurrency"] == 1000
    assert "requestConcurrency" not in benchmark["phases"][0]
    assert benchmark["runtime"]["workersPerPod"] == 8
    assert manifest["spec"]["podTemplate"]["env"][0]["valueFrom"]["secretKeyRef"] == {
        "name": "aiperf-agent-deepseek-test-abc123-api-key",
        "key": "key",
    }


def test_build_manifest_rejects_non_divisible_worker_layout() -> None:
    settings = Settings(operator_token=SecretStr("operator-token"))
    request = BenchmarkRequest(
        model="model",
        url="https://example.test",
        api_key=SecretStr("key"),
        workers=10,
        workers_per_pod=6,
    )

    try:
        build_manifest(
            request,
            settings=settings,
            job_name="job-abc123",
            secret_name="secret-abc123",
        )
    except ValueError as exc:
        assert "multiple" in str(exc)
    else:
        raise AssertionError("expected worker layout validation to fail")


def test_build_manifest_selects_a_divisor_for_default_pod_packing() -> None:
    settings = Settings(operator_token=SecretStr("operator-token"))
    request = BenchmarkRequest(
        model="model",
        url="https://example.test",
        api_key=SecretStr("key"),
        workers=30,
    )

    manifest = build_manifest(
        request,
        settings=settings,
        job_name="job-abc123",
        secret_name="secret-abc123",
    )

    assert manifest["spec"]["benchmark"]["runtime"]["workersPerPod"] == 6
