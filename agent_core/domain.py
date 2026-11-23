"""领域包加载。

一个领域 = `domains/<name>/domain.yaml` + 该领域自己的文档与评测题。
核心代码不出现任何行业词汇，切换领域只改配置。
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from agent_core.config import PROJECT_ROOT, get_settings


class DomainError(ValueError):
    """领域配置缺失或格式不正确。"""


@dataclass(frozen=True)
class DomainRouting:
    """三类意图的判定说明，会被拼进路由提示词。"""

    database: str
    knowledge: str
    chat: str


@dataclass(frozen=True)
class Domain:
    name: str
    display_name: str
    description: str
    system_prompt: str
    routing: DomainRouting
    tool_hints: dict[str, str]
    examples: tuple[str, ...]
    docs_dir: Path
    eval_questions: Path

    def hint(self, tool_name: str) -> str:
        return self.tool_hints.get(tool_name, "").strip()


ROUTING_KEYS = ("database", "knowledge", "chat")


def available_domains(domains_dir: Path | None = None) -> list[str]:
    base = Path(domains_dir or get_settings().domains_dir)
    return sorted(path.parent.name for path in base.glob("*/domain.yaml"))


def load_domain(name: str | None = None, domains_dir: Path | None = None) -> Domain:
    """按名称加载领域；name 为空时取配置中的 AGENT_DOMAIN。"""
    base = Path(domains_dir or get_settings().domains_dir)
    domain_name = (name or get_settings().agent_domain).strip()
    return _load_domain(domain_name, str(base))


def get_domain() -> Domain:
    return load_domain()


def clear_domain_cache() -> None:
    """测试或多领域切换时清空缓存。"""
    _load_domain.cache_clear()


@lru_cache(maxsize=16)
def _load_domain(name: str, base_str: str) -> Domain:
    base = Path(base_str)
    path = base / name / "domain.yaml"
    if not path.is_file():
        available = ", ".join(available_domains(base)) or "无"
        raise DomainError(f"找不到领域配置：{path}（可用领域：{available}）")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise DomainError(f"领域配置解析失败：{path}：{exc}") from exc

    if not isinstance(data, dict):
        raise DomainError(f"领域配置必须是键值结构：{path}")

    system_prompt = _require_text(data, "system_prompt", path)
    routing = _build_routing(data.get("routing"), path)
    tool_hints = _build_tool_hints(data.get("tool_hints"), path)

    return Domain(
        name=name,
        display_name=str(data.get("display_name") or name),
        description=str(data.get("description") or ""),
        system_prompt=system_prompt,
        routing=routing,
        tool_hints=tool_hints,
        examples=_build_examples(data.get("examples"), path),
        docs_dir=_resolve_path(data.get("docs_dir") or f"domains/{name}/docs", path),
        eval_questions=_resolve_path(
            data.get("eval_questions") or f"domains/{name}/eval_questions.json",
            path,
            must_exist=False,
        ),
    )


def _require_text(data: dict[str, Any], key: str, path: Path) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise DomainError(f"领域配置缺少必填字段 {key}：{path}")
    return value.strip()


def _build_routing(raw: Any, path: Path) -> DomainRouting:
    if not isinstance(raw, dict):
        raise DomainError(f"领域配置缺少 routing 段：{path}")
    values = {}
    for key in ROUTING_KEYS:
        value = raw.get(key)
        if not isinstance(value, str) or not value.strip():
            raise DomainError(f"routing.{key} 必须是非空字符串：{path}")
        if "{" in value or "}" in value:
            raise DomainError(f"routing.{key} 不能包含花括号（会破坏提示词格式化）：{path}")
        values[key] = value.strip()
    return DomainRouting(**values)


def _build_tool_hints(raw: Any, path: Path) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise DomainError(f"tool_hints 必须是键值结构：{path}")
    return {str(key): str(value) for key, value in raw.items() if str(value).strip()}


def _build_examples(raw: Any, path: Path) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise DomainError(f"examples 必须是字符串列表：{path}")
    return tuple(str(item).strip() for item in raw if str(item).strip())


def _resolve_path(value: Any, config_path: Path, must_exist: bool = True) -> Path:
    path = Path(str(value))
    if path.is_absolute():
        return path
    resolved = PROJECT_ROOT / path
    if must_exist and not resolved.exists():
        raise DomainError(f"路径不存在：{resolved}（在 {config_path} 中配置）")
    return resolved


__all__ = [
    "Domain",
    "DomainError",
    "DomainRouting",
    "available_domains",
    "clear_domain_cache",
    "get_domain",
    "load_domain",
]
