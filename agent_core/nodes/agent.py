"""Agent 节点：调用绑定了工具的模型，并根据 tool_calls 决定下一步。"""

from __future__ import annotations

from typing import Literal

from agent_core.llm import get_llm_with_tools
from agent_core.prompts import PLAN_REMINDER
from agent_core.state import State


def agent_node(state: State) -> dict:
    messages = list(state["messages"])
    plan = state.get("plan", "")
    # 如果有规划，就在调用模型前追加一条提醒
    if plan:
        messages.append({"role": "system", "content": PLAN_REMINDER.format(plan=plan)})
    response = get_llm_with_tools().invoke(messages)
    return {"messages": [response]}


def should_continue(state: State) -> Literal["tools", "end"]:
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tools"
    return "end"


__all__ = ["agent_node", "should_continue"]
