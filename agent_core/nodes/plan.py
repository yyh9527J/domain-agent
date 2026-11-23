"""规划节点：只产出执行计划，不写回对话历史。"""

from __future__ import annotations

from agent_core.core.messages import get_last_user_question
from agent_core.llm import get_llm
from agent_core.logging_setup import get_logger
from agent_core.prompts import PLAN_PROMPT
from agent_core.state import State

logger = get_logger(__name__)


def plan_node(state: State) -> dict:
    question = get_last_user_question(state["messages"])
    response = get_llm().invoke([{"role": "user", "content": PLAN_PROMPT.format(question=question)}])
    plan_text = response.content or ""
    logger.info("执行计划：%s", plan_text.replace("\n", " "))
    # 只把计划放进 state 供 agent 参考，不写进对话历史，避免多轮累积污染上下文
    return {"plan": plan_text}


__all__ = ["plan_node"]
