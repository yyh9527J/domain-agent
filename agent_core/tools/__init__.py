"""工具包入口：按固定顺序注册全部工具并导出 OpenAI schema。"""

from __future__ import annotations

from agent_core.tools import db_tools, export_tools, file_tools, kb_tools, time_tools
from agent_core.tools.registry import ToolRegistry, ToolSpec, registry

_MODULES = (file_tools, db_tools, kb_tools, export_tools, time_tools)

for _module in _MODULES:
    for _spec in _module.SPECS:
        registry.register(_spec)

OPENAI_TOOLS = registry.openai_schemas()

__all__ = ["OPENAI_TOOLS", "ToolRegistry", "ToolSpec", "registry"]
