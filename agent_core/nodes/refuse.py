"""拒答节点：对写库/越权请求给出礼貌、明确的拒绝。"""

from __future__ import annotations

from agent_core.core.messages import get_last_user_question
from agent_core.llm import get_llm
from agent_core.prompts import REFUSE_PROMPT
from agent_core.state import State


def refuse_node(state: State) -> dict:
    question = get_last_user_question(state["messages"])
    response = get_llm().invoke([{"role": "user", "content": REFUSE_PROMPT.format(question=question)}])
    return {"messages": [response]}


__all__ = ["refuse_node"]
