"""MCP 入口与工具注册表的一致性：不启动服务、不联网。"""

from __future__ import annotations

import inspect

from agent_core import mcp_server
from agent_core.tools import registry


def test_handler_signature_matches_spec():
    for spec in registry.specs():
        handler = mcp_server._build_handler(spec)
        signature = inspect.signature(handler)
        properties = list(spec.parameters.get("properties") or {})
        assert list(signature.parameters) == properties, spec.name

        required = [
            name for name, parameter in signature.parameters.items() if parameter.default is inspect.Parameter.empty
        ]
        assert required == spec.required_args, spec.name


def test_optional_none_arguments_are_dropped(monkeypatch):
    captured = {}

    def fake_execute(name, arguments):
        captured["name"] = name
        captured["arguments"] = arguments
        return "ok"

    monkeypatch.setattr(mcp_server.registry, "execute", fake_execute)

    spec = next(item for item in registry.specs() if item.name == "ask_knowledge_base")
    handler = mcp_server._build_handler(spec)
    handler(question="宿舍几点熄灯", file_path="domains/campus/docs/宿舍管理规定.md")

    assert captured["name"] == "ask_knowledge_base"
    assert captured["arguments"] == {"question": "宿舍几点熄灯", "file_path": "domains/campus/docs/宿舍管理规定.md"}
