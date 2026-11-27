# Domain Agent

[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/langgraph-0.2%2B-green)](https://langchain-ai.github.io/langgraph/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.115%2B-teal)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

领域配置化的 **LangGraph 数据 / 文档助手框架**，内置校园示例。

核心能力与行业无关：自然语言提问 → 意图路由 → 只读 SQL 或本地文档检索 → 工具调用 → 回答。
换一个行业只需新增 `domains/<name>/` 配置包，不改代码。

> 本仓库最初是一个 800 多行的单文件校园助手脚本，现已重构为可安装、可测试、可部署的工程。

## 功能

- **意图路由**：数据库 / 文档 / 闲聊三条路径；写库、越权请求由规则优先拦截并拒答
- **Text-to-SQL**：先看表结构再查询，结果按行数 + 字符数双重截断
- **只读硬约束**：`check_sql` 去注释、拒绝多语句、拒绝 DDL/DML/系统库/耗时函数
- **本地知识库**：按行切片（约 300 字、50 字重叠）→ bge-m3 向量 → 余弦相似度 Top-K，带行号出处
- **多数据库连接**：命名连接管理，测试连通后才切换，切换失败自动回滚
- **文件安全边界**：文件工具只能访问工作目录内部，realpath 校验防目录穿越
- **领域配置化**：提示词、业务表说明、文档目录、评测题全部放在领域包里
- **双入口**：命令行 REPL + FastAPI HTTP 服务（多轮会话、请求 ID、可选 API Key）
- **MCP 工具服务**：工具注册表可直接挂载为 MCP Server（stdio），Claude Desktop / Cursor 复用同一套工具与 schema
- **可观测性**：统一 logging，日志带 `request_id`，工具参数自动脱敏密码

## 领域包

```
domains/
├── general/               # 默认领域：通用数据与文档助手
│   ├── domain.yaml
│   ├── docs/
│   └── (可选) eval_questions.json
└── campus/                # 示例领域：校园场景
    ├── domain.yaml
    ├── docs/
    └── eval_questions.json
```

通过环境变量切换领域：

```powershell
$env:AGENT_DOMAIN = "campus"   # 不设置时为 general
```

新增领域时复制一份 `domains/general`，改配置和文档即可。完整字段说明见
[domains/README.md](domains/README.md)。

## 架构

```mermaid
flowchart LR
    START((START)) --> ROUTE[route<br/>规则 + 意图分类]
    ROUTE -->|database| PLAN[plan]
    ROUTE -->|knowledge / chat| AGENT[agent]
    ROUTE -->|写库 / 越权| REFUSE[refuse] --> END1((END))
    PLAN --> AGENT
    AGENT -->|有 tool_calls| TOOL[tool]
    TOOL --> AGENT
    AGENT -->|无 tool_calls| END2((END))
```

```mermaid
flowchart TB
    subgraph 接入层
        CLI[app/cli.py]
        API[app/main.py<br/>FastAPI]
    end
    subgraph 会话层
        CHAT[agent_core/chat.py<br/>历史裁剪 / 会话隔离 / 错误转换]
    end
    subgraph 图执行层
        GRAPH[agent_core/graph.py]
        NODES[nodes/: route / plan / agent / tool / refuse]
    end
    subgraph 工具层
        REG[tools/registry.py<br/>声明式注册 + 统一执行]
        FILE[file_tools]
        DB[db_tools]
        KB[kb_tools]
        CSV[export_tools]
        TIME[time_tools]
    end
    subgraph 配置与纯逻辑
        DOMAIN[domain.py<br/>领域包加载]
        PATHS[core/paths.py]
        SEC[core/security.py]
        CHUNK[core/chunking.py]
        RES[core/results.py]
        MSG[core/messages.py]
    end
    CLI --> CHAT
    API --> CHAT
    CHAT --> GRAPH --> NODES --> REG
    REG --> FILE & DB & KB & CSV & TIME
    FILE --> PATHS
    DB --> SEC & RES
    CSV --> SEC & PATHS
    KB --> CHUNK
    CHAT --> MSG
    DOMAIN --> CHAT & NODES & DB & KB
```

## 目录结构

```
domain-agent/
├── agent_core/            # 核心包（与行业无关）
│   ├── config.py          # pydantic-settings 集中配置
│   ├── domain.py          # 领域包加载与校验
│   ├── logging_setup.py   # 统一日志 + request_id + 脱敏
│   ├── llm.py             # 模型懒加载
│   ├── prompts.py         # 通用提示词模板
│   ├── state.py           # LangGraph State
│   ├── graph.py           # 图装配
│   ├── chat.py            # 会话服务（多轮、裁剪、异常）
│   ├── core/              # 与框架无关的纯逻辑（重点单测对象）
│   │   ├── paths.py       # 工作目录路径校验
│   │   ├── security.py    # SQL 只读守卫 / 参数脱敏
│   │   ├── chunking.py    # 文本切片
│   │   ├── results.py     # 结果截断
│   │   └── messages.py    # 历史裁剪 / 工具调用提取
│   ├── nodes/             # 图节点
│   └── tools/             # 11 个工具 + 注册表
├── app/
│   ├── cli.py             # 命令行入口
│   ├── main.py            # FastAPI 入口
│   └── static/index.html  # 聊天页面（原生 HTML/CSS/JS，无前端构建）
├── domains/               # 领域包
│   ├── general/           # 默认通用领域
│   ├── campus/            # 校园示例领域
│   └── README.md          # 领域包格式与新增指南
├── tests/                 # pytest 单测（不联网、不连库、不加载模型）
├── eval/run_eval.py       # 离线评测脚本
├── pyproject.toml
├── requirements.txt
└── .env.example
```

## 快速开始

### 1. 安装

```powershell
cd E:\domain-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### 2. 配置

```powershell
Copy-Item .env.example .env
```

至少填写：

| 变量 | 说明 |
| --- | --- |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | 只读查询的 MySQL |
| `DB_SSL_DISABLED` | 本地 MySQL 报 2013/Lost connection 时设为 `true` |
| `AGENT_DOMAIN` | 领域包名，默认 `general` |
| `AGENT_WORKSPACE_ROOT` | 文件工具可访问的根目录，默认项目根目录 |
| `SERVICE_API_KEY` | 可选，HTTP 服务的 `X-API-Key` |
| `KB_MODEL_NAME` | 向量模型，默认 `BAAI/bge-m3`（首次运行需本地已有模型） |

如果已有旧的环境文件（例如 `1023/4/study2026.env`），也可以直接指定：

```powershell
$env:AGENT_ENV_FILE = "C:\Users\XZDFG\Desktop\1023\4\study2026.env"
```

只做文档问答时不需要数据库；要问数据类问题才需要配置 MySQL。

### 3. 运行

```powershell
# 命令行
python -m app.cli

# HTTP 服务（浏览器聊天页面 + API）
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 `http://127.0.0.1:8000/` 是聊天界面；`http://127.0.0.1:8000/docs` 是自动生成的 API 文档。

Windows 下也可以直接双击 `start.bat`：默认使用 8000，传入参数即可换端口（如 `start.bat 8001`）；端口被占用或缺少 `.env` 时会给出提示。

网页端还提供两个入口：

- **数据库连接**（右上角）：查看已保存的连接、切换当前连接、新增并测试连接；密码不会回显。
- **文件分析**（输入框左侧回形针）：输入工作目录内的文件路径，可附带问题，直接读取文件内容后分析。
  路径受 `AGENT_WORKSPACE_ROOT` 限制，不能访问工作目录之外的文件。

### 4. MCP Server（可选）

11 个工具也能以 MCP 协议对外提供，供 Claude Desktop / Cursor / Claude Code 等宿主直接调用，
不必经过本项目的 LangGraph 编排：

```powershell
python -m agent_core.mcp_server        # stdio 传输
```

在宿主的 MCP 配置里挂载（路径按实际位置修改）：

```json
{
  "mcpServers": {
    "domain-agent": {
      "command": "python",
      "args": ["-m", "agent_core.mcp_server"],
      "cwd": "E:\\domain-agent"
    }
  }
}
```

MCP 侧的 `inputSchema` 直接由 `ToolSpec.parameters` 生成，新增工具只需登记 `SPECS`，
LangGraph 与 MCP 两个入口同时生效。SQL 只读守卫、工作目录越界校验、参数脱敏在
MCP 调用路径上同样生效；stdio 模式下日志统一走 stderr，不会污染协议报文。

## API

### `POST /chat`

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "学校一共有多少名学生？"}'
```

```json
{
  "session_id": "6f1c...",
  "answer": "学校一共有 28 名学生。",
  "route": "database",
  "used_tools": ["get_database_table", "query_database"],
  "latency_ms": 3210
}
```

多轮对话时把上一轮的 `session_id` 原样传回即可。

### 其他接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/` | 聊天页面（HTML） |
| `GET` | `/health` | 健康检查（不需要鉴权），返回当前领域 |
| `GET` | `/domain` | 当前领域的名称、描述与示例问题 |
| `GET` | `/tools` | 已注册工具及 JSON Schema |
| `GET` | `/database/connections` | 已保存的数据库连接（不含密码） |
| `POST` | `/database/connections` | 新增连接，测试成功后立即切换 |
| `POST` | `/database/connections/{name}/switch` | 切换到指定连接 |
| `POST` | `/files/analyze` | 读取工作目录内的文件并调用模型分析 |
| `DELETE` | `/sessions/{session_id}` | 清空指定会话 |

响应头会回传 `X-Request-ID`；请求时也可以自带该头，便于日志串联。

## 评测

内置的 40 题示例属于 `campus` 领域：

```powershell
$env:AGENT_DOMAIN = "campus"
python -m eval.run_eval
python -m eval.run_eval --category knowledge --limit 5
python -m eval.run_eval --min-pass-rate 0.8   # 低于阈值时退出码为 1
```

默认读取当前领域包的 `eval_questions.json` 和 `docs/`，结果写到
`eval/results-<domain>.json`，包含：

- 总通过率、分类通过率
- 工具命中率（是否调用了 `expected_tools` 中的全部工具）
- 关键词命中率（`must_contain`）
- 端到端延迟 `P50` / `P95`
- 每道题的 `used_tools`、耗时、错误、答案摘要

评测会真实调用模型与数据库，需要先完成 `.env` 配置。`general` 领域默认没有评测题，
给自定义领域添加 `eval_questions.json` 后即可直接运行。

## 测试与代码质量

```powershell
python -m pytest          # 单测：路径越界、SQL 守卫、切片、截断、消息裁剪、工具注册表、领域包、HTTP
ruff check .
python -m compileall -q agent_core app eval
```

单测不访问网络、不连接数据库、不加载向量模型，可在 CI 中直接运行。

## 关键设计

| 问题 | 做法 |
| --- | --- |
| 换行业要改代码 | 领域包只描述“是什么”，核心只负责“怎么做”；提示词、工具提示、文档、评测题全部外置 |
| 工具越权写库 | 提示词约束 + `check_sql` 代码级只读守卫，双层防护；规则先拦截明显写库意图 |
| 模型幻觉表名 | 提示词要求先 `get_database_table`，评测的 `expected_tools` 会检查工具链 |
| 上下文无限增长 | 每轮只保留 system + 最近 N 条；裁剪点落在 ToolMessage 上时自动丢弃孤立消息 |
| 文件目录穿越 | `realpath` 解析后比较父目录，拒绝 `../` 与同前缀兄弟目录 |
| 结果撑爆上下文 | 行数上限 + 字符数上限，双重截断并提示模型缩小范围 |
| 首次响应慢 | 向量模型与 LLM 客户端均懒加载，只查库时不加载 bge-m3 |
| 密码进日志 | 工具参数统一走 `mask_sensitive` 脱敏 |
| 工具只能给本项目用 | 注册表直接导出 MCP Server，外部宿主复用同一份工具与 schema，不写第二遍 |
| 单文件难维护 | 接入层 / 会话层 / 图执行层 / 工具层 / 纯逻辑层分层，依赖单向向下 |

## 与原版的关系

行为保持不变：同样的 11 个工具、同样的图结构、同样的返回文案与截断阈值。差异只在工程形态：

- 单文件 → 分层可安装包
- `if/elif` 工具分发 → 注册表
- 全局变量配置 → `pydantic-settings`
- `print` → 标准 `logging` + `request_id`
- 只有 REPL → REPL + FastAPI
- 硬编码校园提示词 → 领域配置包
- 无测试 → pytest 单测 + ruff
- 手工跑题 → 一键评测与指标汇总

## 可以写进简历的表述

- 将 800 行单文件 LangGraph Agent 重构为分层可安装框架：接入、会话、图执行、工具注册、纯逻辑五层解耦，新增工具只需声明 `ToolSpec`。
- 设计领域配置化机制：提示词、业务表说明、文档目录、评测集统一由 `domain.yaml` 驱动，切换行业零代码改动。
- 设计 Text-to-SQL 只读安全链路：正则规则预拦截 + SQL 注释剥离 + 单语句校验 + 21 条危险模式黑名单，配合单测覆盖。
- 实现本地知识库 RAG：按行切片与重叠窗口、bge-m3 向量化、文件签名 LRU 缓存、相似度阈值回退策略，回答带行号出处。
- 提供 FastAPI 服务与 CLI 双入口，支持多轮会话隔离、历史裁剪、`X-Request-ID` 全链路日志和 API Key 鉴权。
- 实现数据库连接管理与本地文件分析：连接信息脱敏返回、切换前先测连通性，文件路径做工作目录越界校验。
- 搭建 40 题离线评测：统计总/分类通过率、工具命中率、关键词命中率与 P50/P95 延迟，结果落盘为 JSON，可接入 CI 回归。
- 将 11 个工具封装为标准 MCP Server（stdio）：`inputSchema` 由 `ToolSpec` 自动生成，LangGraph 与 MCP 共用同一份声明；只读守卫与参数脱敏在 MCP 路径同样生效。

## Roadmap

- 第二个领域示例（如 IT 运维知识库）以验证配置化边界
- LangGraph Checkpointer 持久化会话（当前为进程内 LRU）
- Dockerfile / GitHub Actions
- 更细的 SQL EXPLAIN 与慢查询保护

## 相关项目

同作者的另一个 LangGraph + FastAPI 项目：
- [general-search-agent](https://github.com/yyh9527J/general-search-agent) — 通用网页搜索 Agent，支持招聘、商品检索，意图确认门禁 + 博查 API + SQLite 去重 + CSV 导出。

## License

MIT License — 详见 [LICENSE](LICENSE) 文件。本项目仅供学习交流使用，商用请遵守 DeepSeek API 的各自条款。

## 作者

[yyh9527J · GitHub](https://github.com/yyh9527J)
