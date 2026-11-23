"""LangGraph 图装配。

START → route（条件边）
  ├─ database → plan → agent ⇄ tool
  ├─ knowledge / chat → agent ⇄ tool
  └─ refuse → END
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from agent_core.nodes.agent import agent_node, should_continue
from agent_core.nodes.plan import plan_node
from agent_core.nodes.refuse import refuse_node
from agent_core.nodes.route import route_next, route_node
from agent_core.nodes.tool import tool_node
from agent_core.state import State


def build_graph():
    """编译并返回可执行的图。"""
    builder = StateGraph(State)

    builder.add_node("route", route_node)
    builder.add_node("plan", plan_node)
    builder.add_node("agent", agent_node)
    builder.add_node("tool", tool_node)
    builder.add_node("refuse", refuse_node)

    builder.add_edge(START, "route")
    builder.add_conditional_edges(
        "route",
        route_next,
        {"plan": "plan", "agent": "agent", "refuse": "refuse"},
    )
    builder.add_edge("plan", "agent")
    builder.add_edge("refuse", END)
    builder.add_conditional_edges("agent", should_continue, {"tools": "tool", "end": END})
    builder.add_edge("tool", "agent")

    return builder.compile()


# 模块级单例：CLI、HTTP、评测共用同一张图（图本身无状态）
graph = build_graph()

__all__ = ["build_graph", "graph"]
