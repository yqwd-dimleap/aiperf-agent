# AIPerf Agent 中文说明

`aiperf-agent` 是 AIPerf 的 MCP 编排服务。它让 Codex、Claude 或其他 MCP 客户端通过自然语言创建和管理 Kubernetes 压测任务。

Agent 接收用户提供的模型名称、推理地址和 API Key，自动创建任务专用的 Kubernetes Secret，然后通过 AIPerf Operator 提交 `AIPerfJob`。

## 工作流程

```text
用户 / Codex
    -> aiperf-agent MCP Server
    -> 创建本次任务的临时 Secret
    -> 创建 AIPerfJob
    -> AIPerf Operator 创建 Worker Pod
    -> Worker 向推理服务发送压测请求
    -> Agent 查询状态并返回结果
```

模型请求由 AIPerf Worker 发出。MCP Server 负责任务编排、凭据注入和状态查询。

## MCP 工具

| 工具 | 作用 |
| --- | --- |
| `submit_benchmark` | 创建一个 AIPerf 压测任务 |
| `get_benchmark_status` | 查询任务阶段、Worker 就绪数和实时指标 |
| `cancel_benchmark` | 请求取消正在运行的任务 |
| `get_benchmark_results` | 查询聚合指标和结果 epoch |

## 配置项

配置通过环境变量读取，前缀是 `AIPERF_AGENT_`。

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `AIPERF_AGENT_OPERATOR_BASE_URL` | `http://aiperf-operator.aiperf-system:8081` | AIPerf Operator Results API 地址 |
| `AIPERF_AGENT_OPERATOR_TOKEN` | 必填 | 调用 Operator 写接口的 Bearer Token |
| `AIPERF_AGENT_BENCHMARK_NAMESPACE` | `aiperf-system` | AIPerfJob 和临时 Secret 所在 namespace |
| `AIPERF_AGENT_MCP_AUTH_TOKEN` | 空 | MCP HTTP 接口的 Bearer Token。为空时不启用 MCP 鉴权 |
| `AIPERF_AGENT_HOST` | `0.0.0.0` | HTTP 监听地址 |
| `AIPERF_AGENT_PORT` | `8000` | HTTP 监听端口 |
| `AIPERF_AGENT_DEFAULT_WORKERS` | `32` | 默认 Worker 总数 |
| `AIPERF_AGENT_DEFAULT_WORKERS_PER_POD` | `8` | 默认每个 Pod 的 Worker 数量 |
| `AIPERF_AGENT_MAX_WORKERS` | `256` | 单个任务允许的 Worker 上限 |
| `AIPERF_AGENT_MAX_CONCURRENCY` | `10000` | 单个任务允许的并发上限 |
| `AIPERF_AGENT_MAX_REQUEST_RATE` | `10000` | 单个任务允许的请求速率上限 |

## 本地运行

需要 Python 3.11 或更高版本，以及 `uv`。

```bash
cd ~/code/aiperf-agent
uv sync

export AIPERF_AGENT_OPERATOR_BASE_URL='http://aiperf-operator.aiperf-system:8081'
export AIPERF_AGENT_OPERATOR_TOKEN='operator-bearer-token'
export AIPERF_AGENT_MCP_AUTH_TOKEN='mcp-client-token'

uv run aiperf-agent
```

服务启动后：

```text
MCP 地址    http://127.0.0.1:8000/mcp
健康检查    http://127.0.0.1:8000/healthz
```

## Kubernetes 部署

部署文件位于 [`deploy/kubernetes.yaml`](deploy/kubernetes.yaml)。它包含：

- `aiperf-agent` namespace
- Agent ServiceAccount
- 仅允许操作 benchmark namespace 中 Secret 的 Role 和 RoleBinding
- Agent 配置 Secret
- Agent Deployment
- Agent ClusterIP Service

先修改 `deploy/kubernetes.yaml` 中的占位 Token：

```yaml
stringData:
  operator-token: replace-me
  mcp-token: replace-me
```

构建并推送镜像，然后将 Deployment 中的 `image` 修改为实际镜像地址：

```bash
docker build -t registry.example.com/aiperf-agent:0.1.0 .
docker push registry.example.com/aiperf-agent:0.1.0
```

应用 Kubernetes 资源：

```bash
kubectl apply -f deploy/kubernetes.yaml
kubectl get pods -n aiperf-agent
kubectl get service -n aiperf-agent aiperf-mcp
```

## Kubernetes 权限

Agent ServiceAccount 在 `aiperf-system` namespace 只有以下 Secret 权限：

```text
secrets: create, get, patch, delete
```

这些权限分别用于：

- 创建每个任务专用的 API Key Secret
- 给 Secret 设置对应 AIPerfJob 的 OwnerReference
- 处理重复创建或清理场景
- 删除临时 Secret

AIPerf Operator 继续负责 AIPerfJob、JobSet、Pod、ConfigMap、Service 和 benchmark RBAC。Agent 不需要直接创建 JobSet 或 Pod。

## Codex 配置

MCP Service 需要通过内部 Ingress、网关或其他方式暴露到 Codex 客户端可以访问的地址。例如：

```text
https://aiperf-mcp.internal.example.com/mcp
```

在用户机器上配置 Codex：

```bash
export AIPERF_MCP_TOKEN='mcp-client-token'

codex mcp add aiperf \
  --url 'https://aiperf-mcp.internal.example.com/mcp' \
  --bearer-token-env-var AIPERF_MCP_TOKEN
```

检查配置：

```bash
codex mcp list
codex mcp get aiperf --json
```

## 用户如何发起压测

Codex 配置完成后，用户可以直接输入自然语言：

```text
帮我压测 deepseek-v4.1-flash-1214。
模型地址是 https://aigw.bce.baidu.com。
API Key 是 sk-xxxxxx。
请求速率 166.6667 QPS，并发 1000，持续 5 分钟。
```

Codex 会调用 `submit_benchmark`，Agent 自动创建 Secret 和 AIPerfJob。

用户可以继续查询：

```text
刚才的压测进展怎么样？
```

或者取消任务：

```text
停止刚才的压测。
```

## 默认压测配置

`submit_benchmark` 默认使用以下配置：

```text
输入长度             128 tokens
输出长度             64 tokens
请求速率             166.6667 req/s
并发                 1000
压测时长             300 秒
优雅结束时间         30 秒
Worker 总数          32
每 Pod Worker 数量   自动选择可整除的值，32 Worker 默认使用 8
请求超时             30 秒
流式响应             开启
服务端 Token 统计    开启
HTTP trace           开启
```

Constant rate 阶段使用 `concurrency` 作为并发上限。Agent 生成的配置不会写入当前 Operator 版本不接受的 `requestConcurrency` 字段。

## API Key 传递

用户每次都可以在自然语言中提供新的 `apiKey`。Agent 会执行以下步骤：

1. 生成唯一任务名称
2. 创建任务专用 Secret
3. 将 Secret 引用写入 `podTemplate.env`
4. 把 `<redacted>` 写入 AIPerfJob 的 endpoint 配置
5. 由 Worker 通过 `AIPERF_INJECTED_API_KEY` 恢复真实 API Key

AIPerfJob 删除时，Kubernetes 会根据 OwnerReference 回收对应 Secret。

## 并发任务

多个用户可以同时提交任务。每个任务都有独立的：

- AIPerfJob
- Secret
- JobSet
- Controller Pod
- Worker Pod
- job ID

Agent 的 MCP Server 使用无状态 HTTP 模式，适合部署多个副本。AIPerf Operator 负责并行协调多个 AIPerfJob。

需要根据集群容量设置 `AIPERF_AGENT_MAX_WORKERS`、`AIPERF_AGENT_MAX_CONCURRENCY` 和 `AIPERF_AGENT_MAX_REQUEST_RATE`，避免多个用户同时产生超出集群承载能力的流量。

## 验证

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv build
```

当前仓库的测试覆盖配置生成和 Worker Pod 打包校验。真实 Kubernetes 集群上的 Operator、Secret 和推理网关联调需要在目标集群中执行。
