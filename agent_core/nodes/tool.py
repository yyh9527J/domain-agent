"""工具节点：把模型发起的 tool_calls 交给注册表执行。"""

from __future__ import annotations

from langchain_core.messages import ToolMessage

from agent_core.state import State
from agent_core.tools import registry


def tool_node(state: State) -> dict:
    last_message = state["messages"][-1]
    tool_messages = []

    for tool_call in last_message.tool_calls:
        result = registry.execute(tool_call["name"], tool_call.get("args") or {})
        tool_messages.append(ToolMessage(content=str(result), tool_call_id=tool_call["id"]))

    return {"messages": tool_messages}


__all__ = ["tool_node"]
