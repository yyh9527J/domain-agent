"""把工具注册表暴露为 MCP Server（stdio）。

MCP 侧的 inputSchema 直接取自 ToolSpec.parameters，与 LangGraph 的 function calling
共用同一份声明：新增工具只需在 tools/*.py 里登记 SPECS，两个入口同时生效，不会 schema 分叉。

启动：python -m agent_core.mcp_server
"""

from __future__ import annotations

import inspect
import logging
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer

from agent_core.tools import registry
from agent_core.tools.registry import ToolSpec

_JSON_TYPE_TO_PYTHON: dict[str, type] = {
    "string": str,
    "integer": int,
    "number": float,
    "boolean": bool,
    "array": list,
    "object": dict,
}


def _build_handler(spec: ToolSpec) -> Any:
    """按 JSON Schema 还原出带真实签名的函数，MCP 才能生成等价的 inputSchema。"""
    required = set(spec.required_args)
    parameters = []
    for name, schema in (spec.parameters.get("properties") or {}).items():
        annotation = _JSON_TYPE_TO_PYTHON.get(str(schema.get("type")), str)
        if name in required:
            parameters.append(inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, annotation=annotation))
        else:
            parameters.append(
                inspect.Parameter(
                    name,
                    inspect.Parameter.KEYWORD_ONLY,
                    annotation=annotation | None,
                    default=None,
                )
            )

    def handler(**kwargs: Any) -> str:
        # 调用方没传的可选参数会是 None，交给 handler 的默认值处理
        return registry.execute(spec.name, {key: value for key, value in kwargs.items() if value is not None})

    handler.__name__ = spec.name
    handler.__doc__ = spec.description
    handler.__signature__ = inspect.Signature(parameters)  # type: ignore[attr-defined]
    return handler


server = MCPServer(
    name="domain-agent",
    instructions=(
        "只读的数据与文档检索工具集。查询数据前先调用 get_database_table 确认表结构；"
        "SQL 只允许 SELECT，写库与越权请求会被守卫拒绝。"
    ),
)

for _spec in registry.specs():
    server.add_tool(_build_handler(_spec), name=_spec.name, description=_spec.description)


def main() -> None:
    # stdio 模式 stdout 只能承载协议报文，日志必须走 stderr，否则客户端解析会失败
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
