"""LangChain 消息列表的通用处理：裁剪、取最后一条用户消息、工具调用提取。

这里同时兼容 dict 形式与 BaseMessage 对象，便于 CLI、HTTP 和评测复用。
"""

from __future__ import annotations

from typing import Any


def _role(message: Any) -> str | None:
    if isinstance(message, dict):
        return message.get("role")
    return getattr(message, "type", None)


def is_tool_message(message: Any) -> bool:
    return _role(message) in ("tool",)


def is_system_message(message: Any) -> bool:
    return _role(message) == "system"


def is_user_message(message: Any) -> bool:
    return _role(message) in ("user", "human")


def trim_messages(messages: list[Any], max_messages: int = 20) -> list[Any]:
    """保留 system 消息 + 最近 max_messages 条对话。

    裁剪点可能落在 ToolMessage 上，缺少对应的 tool_calls 会被模型接口拒绝，
    因此把开头孤立的 ToolMessage 丢掉；如果全被裁掉，至少保留最后一条用户消息。
    """
    system_messages = [m for m in messages if is_system_message(m)]
    other_messages = [m for m in messages if not is_system_message(m)]

    trimmed = other_messages[-max_messages:]
    while trimmed and is_tool_message(trimmed[0]):
        trimmed.pop(0)

    if not trimmed:
        user_messages = [m for m in other_messages if is_user_message(m)]
        if user_messages:
            trimmed = [user_messages[-1]]

    return system_messages + trimmed


def get_last_user_question(messages: list[Any]) -> str:
    user_messages = [m for m in messages if is_user_message(m)]
    if not user_messages:
        return ""
    last = user_messages[-1]
    if isinstance(last, dict):
        return last.get("content") or ""
    return getattr(last, "content", "") or ""


def get_final_answer(messages: list[Any]) -> str:
    if not messages:
        return ""
    last = messages[-1]
    if isinstance(last, dict):
        return last.get("content") or ""
    return getattr(last, "content", "") or ""


def extract_used_tools(messages: list[Any]) -> list[str]:
    """按出现顺序提取实际调用过的工具名（去重）。"""
    used: list[str] = []
    for message in messages:
        tool_calls = message.get("tool_calls") if isinstance(message, dict) else getattr(message, "tool_calls", None)
        for call in tool_calls or []:
            name = call.get("name") if isinstance(call, dict) else getattr(call, "name", None)
            if name and name not in used:
                used.append(name)
    return used


__all__ = [
    "extract_used_tools",
    "get_final_answer",
    "get_last_user_question",
    "is_system_message",
    "is_tool_message",
    "is_user_message",
    "trim_messages",
]
