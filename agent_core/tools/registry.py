"""工具注册表。

把原来 agent 里一长串 if/elif 分发改成"声明式注册 + 统一执行"：
- 每个工具声明名称、描述、JSON Schema 和实现函数；
- OpenAI function calling 的 schema 由注册表统一导出；
- 执行入口统一做参数校验、异常兜底、耗时与脱敏日志。
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from agent_core.core.security import mask_sensitive
from agent_core.logging_setup import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class ToolSpec:
    """一个可被模型调用的工具。"""

    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})
    handler: Callable[..., str] = field(default=lambda **_: "")

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @property
    def required_args(self) -> list[str]:
        return list(self.parameters.get("required") or [])


class ToolRegistry:
    """保持注册顺序的工具容器。"""

    def __init__(self) -> None:
        self._specs: OrderedDict[str, ToolSpec] = OrderedDict()

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"工具重复注册：{spec.name}")
        self._specs[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def specs(self) -> list[ToolSpec]:
        return list(self._specs.values())

    def names(self) -> list[str]:
        return list(self._specs)

    def openai_schemas(self) -> list[dict[str, Any]]:
        return [spec.openai_schema() for spec in self._specs.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        """执行工具并把所有异常转成可读文本，保证对话不会因工具失败中断。"""
        spec = self.get(name)
        if spec is None:
            return f"未知工具：{name}"

        arguments = arguments or {}
        missing = [key for key in spec.required_args if key not in arguments]
        if missing:
            return f"工具参数缺失：{name} 需要 {', '.join(missing)}"

        logger.info("工具调用 name=%s args=%s", name, mask_sensitive(arguments))
        started = time.perf_counter()
        try:
            result = spec.handler(**arguments)
        except Exception as exc:  # noqa: BLE001 - 工具边界统一兜底
            elapsed = (time.perf_counter() - started) * 1000
            logger.warning("工具失败 name=%s elapsed=%.1fms error=%s", name, elapsed, exc)
            return f"工具执行异常：{exc}"

        elapsed = (time.perf_counter() - started) * 1000
        logger.info("工具完成 name=%s elapsed=%.1fms chars=%d", name, elapsed, len(str(result)))
        return str(result)


# 全局唯一注册表，各工具模块在自己的 SPECS 中声明后由 tools/__init__ 统一注册
registry = ToolRegistry()

__all__ = ["ToolRegistry", "ToolSpec", "registry"]
