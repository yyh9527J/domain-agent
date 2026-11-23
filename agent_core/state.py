"""LangGraph 的 State 定义。"""

from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class State(TypedDict):
    messages: Annotated[list, add_messages]
    plan: str
    route: str
    # 调用方指定路由时跳过意图分类（例如网页端已读取文件内容）
    intent_override: str


__all__ = ["State"]
