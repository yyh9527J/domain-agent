"""意图路由节点。

先用正则拦掉明显的写库/越权请求（省一次模型调用），其余交给模型分类。
"""

from __future__ import annotations

import re
from typing import Literal

from agent_core.core.messages import get_last_user_question
from agent_core.llm import get_llm
from agent_core.logging_setup import get_logger
from agent_core.prompts import build_route_prompt
from agent_core.state import State

logger = get_logger(__name__)

# 明显的写库/越权意图，用规则先拦一层，避免模型去调用工具
WRITE_INTENT = re.compile(
    r"(删除|删掉|清空|修改|改成|改为|更新|插入|新增|建表|创建(一个)?(新)?表|提升|授予|取消权限|管理员"
    r"|drop|delete|update|insert|truncate|alter|create|grant|revoke)",
    re.I,
)


def route_node(state: State) -> dict:
    question = get_last_user_question(state["messages"])

    override = state.get("intent_override") or ""
    if override in {"database", "knowledge", "chat"}:
        logger.info("路由=%s（调用方指定）", override)
        return {"route": override, "messages": []}

    if WRITE_INTENT.search(question):
        logger.info("路由=refuse（命中写库/越权规则）")
        return {"route": "refuse", "messages": []}

    response = get_llm().invoke([{"role": "user", "content": build_route_prompt(question)}])
    text = (response.content or "").strip()

    if "文档" in text:
        route = "knowledge"
    elif "数据库" in text:
        route = "database"
    else:
        route = "chat"

    logger.info("路由=%s", route)
    return {"route": route, "messages": []}


def route_next(state: State) -> Literal["plan", "agent", "refuse"]:
    route = state.get("route", "")
    if route == "database":
        return "plan"
    if route == "refuse":
        return "refuse"
    return "agent"


__all__ = ["WRITE_INTENT", "route_next", "route_node"]
