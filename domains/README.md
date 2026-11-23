# 领域包

每个子目录是一个领域，通过 `AGENT_DOMAIN=<目录名>` 切换。切换领域不需要改任何代码。
默认领域是 `general`（通用数据与文档助手），`campus` 是完整的校园示例。

```
domains/
└── campus/
    ├── domain.yaml          # 领域配置（必需）
    ├── docs/                # 该领域的知识库文档
    └── eval_questions.json  # 该领域的评测题
```

## domain.yaml 字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 否 | 领域标识，默认取目录名 |
| `display_name` | 否 | 展示名称，默认取目录名 |
| `description` | 否 | 服务描述，会出现在 `/docs` 与 `/health` |
| `system_prompt` | 是 | 助手的人设与行为约束 |
| `routing.database` | 是 | 什么算“查数据库”，用于意图分类 |
| `routing.knowledge` | 是 | 什么算“查文档”，用于意图分类 |
| `routing.chat` | 是 | 什么算“闲聊” |
| `tool_hints.query_database` | 否 | 追加到 SQL 工具描述里的业务表说明 |
| `tool_hints.ask_knowledge_base` | 否 | 追加到检索工具描述里的文档说明 |
| `examples` | 否 | 聊天页展示的示例问题列表 |
| `docs_dir` | 否 | 文档目录，默认 `domains/<name>/docs` |
| `eval_questions` | 否 | 评测题路径，默认 `domains/<name>/eval_questions.json` |

注意：`routing` 的三段文字不要包含花括号 `{` `}`，否则会破坏提示词格式化。

## 新增一个领域

1. 复制 `domains/campus` 为 `domains/<新领域>`；
2. 修改 `domain.yaml` 的展示名、system_prompt、routing 和 tool_hints；
3. 替换 `docs/` 下的文档，按需修改 `eval_questions.json`；
4. 启动前切换领域：

```powershell
$env:AGENT_DOMAIN = "<新领域>"
python -m app.cli
```

## 只做文档问答

如果暂时没有数据库，把 `tool_hints.query_database` 留空即可；模型不会主动查库，
用户问数据类问题时也只会得到“无法查询”的回答。文档问答不依赖 MySQL。

## 评测题格式

沿用原项目的结构：`questions` 数组，每题包含 `id`、`category`、`question`、
`expected_tools`、`must_contain`；文档类题目加 `doc_file`。框架只依赖这些字段，
新增分类无需改评测脚本。
