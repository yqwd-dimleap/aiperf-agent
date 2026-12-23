# aiperf-agent

中文使用说明见 [README.zh-CN.md](README.zh-CN.md)。

MCP orchestration service for AIPerf Kubernetes benchmarks.

The server accepts benchmark tools from an MCP client such as Codex, creates a
per-job Kubernetes Secret for the user-provided inference API key, submits an
`AIPerfJob` through the AIPerf Operator Results API, and exposes status,
cancellation, and results tools.

## Tools

- `submit_benchmark` creates a benchmark and returns its job ID.
- `get_benchmark_status` returns live job state and progress.
- `cancel_benchmark` requests asynchronous cancellation.
- `get_benchmark_results` returns aggregate metrics and stored result epochs.

## Local run

```bash
uv sync
export AIPERF_AGENT_OPERATOR_TOKEN='operator-bearer-token'
export AIPERF_AGENT_MCP_AUTH_TOKEN='mcp-client-token'
uv run aiperf-agent
```

The Streamable HTTP MCP endpoint is `http://127.0.0.1:8000/mcp` and the health
endpoint is `http://127.0.0.1:8000/healthz`.

## Codex configuration

```bash
export AIPERF_MCP_TOKEN='mcp-client-token'
codex mcp add aiperf \
  --url 'https://aiperf-mcp.internal.example.com/mcp' \
  --bearer-token-env-var AIPERF_MCP_TOKEN
```

## Kubernetes deployment

1. Replace the two placeholder values in `deploy/kubernetes.yaml` with the
   AIPerf Operator bearer token and MCP client token.
2. Build and publish the image referenced by the Deployment.
3. Apply the manifests.

```bash
kubectl apply -f deploy/kubernetes.yaml
```

The Agent ServiceAccount can create, read, patch, and delete Secrets in the
benchmark namespace. AIPerf Operator remains responsible for AIPerfJob,
JobSet, Pod, ConfigMap, and benchmark RBAC resources.

## Example user request

```text
Run deepseek-v4.1-flash-1214 against https://aigw.bce.baidu.com at 166.6667 QPS,
with concurrency 1000 for 5 minutes. The API key is sk-xxxxxx.
```

For an external Codex client, expose the `aiperf-mcp` Service through an internal
Ingress or gateway and use its `/mcp` URL. The MCP endpoint accepts a bearer
token configured by `AIPERF_AGENT_MCP_AUTH_TOKEN`.
