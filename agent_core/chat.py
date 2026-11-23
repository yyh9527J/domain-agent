"""会话服务：CLI / HTTP / 评测共用的执行入口。

职责：
- 维护多轮会话历史（进程内，LRU 限制会话数）；
- 每次调用前裁剪历史，避免上下文无限增长；
- 统一处理递归超限等异常，向上层返回可读错误。
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from langgraph.errors import GraphRecursionError

from agent_core.config import get_settings
from agent_core.core.messages import extract_used_tools, get_final_answer, trim_messages
from agent_core.graph import graph as default_graph
from agent_core.logging_setup import get_logger
from agent_core.prompts import system_prompt

logger = get_logger(__name__)

RECURSION_MESSAGE = "本次任务步骤过多，已中止，请把问题拆得更具体一些。"


class ChatRunError(RuntimeError):
    """图执行失败（模型/数据库/网络等）。"""


class ChatRecursionError(RuntimeError):
    """单轮工具调用次数超过 recursion_limit。"""


@dataclass
class ChatResult:
    session_id: str
    answer: str
    route: str
    used_tools: list[str] = field(default_factory=list)
    latency_ms: int = 0


class ChatService:
    def __init__(
        self,
        runner: Any | None = None,
        max_history_messages: int | None = None,
        recursion_limit: int | None = None,
        max_sessions: int | None = None,
    ) -> None:
        settings = get_settings()
        self._graph = runner or default_graph
        self._max_history = max_history_messages or settings.max_history_messages
        self._recursion_limit = recursion_limit or settings.recursion_limit
        self._max_sessions = max_sessions or settings.max_session_count
        self._sessions: OrderedDict[str, list[Any]] = OrderedDict()
        self._lock = threading.Lock()

    @property
    def session_count(self) -> int:
        with self._lock:
            return len(self._sessions)

    def reset(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def chat(
        self,
        message: str,
        session_id: str | None = None,
        route_override: str | None = None,
    ) -> ChatResult:
        message = (message or "").strip()
        if not message:
            raise ValueError("消息不能为空")

        session_id = session_id or uuid.uuid4().hex
        with self._lock:
            history = self._sessions.pop(session_id, None)
            if history is None:
                history = [{"role": "system", "content": system_prompt()}]

        messages = [*history, {"role": "user", "content": message}]
        messages = trim_messages(messages, self._max_history)

        started = time.perf_counter()
        try:
            result = self._graph.invoke(
                {
                    "messages": messages,
                    "plan": "",
                    "route": "",
                    "intent_override": route_override or "",
                },
                config={"recursion_limit": self._recursion_limit},
            )
        except GraphRecursionError as exc:
            logger.warning("会话 %s 触发递归上限 %s", session_id, self._recursion_limit)
            raise ChatRecursionError(RECURSION_MESSAGE) from exc
        except Exception as exc:  # noqa: BLE001 - 统一转换后由上层决定状态码
            logger.exception("会话 %s 执行失败", session_id)
            raise ChatRunError(str(exc)) from exc

        latency_ms = int((time.perf_counter() - started) * 1000)
        result_messages = result.get("messages") or []
        answer = get_final_answer(result_messages)
        used_tools = extract_used_tools(result_messages)
        route = result.get("route", "")

        with self._lock:
            self._sessions[session_id] = list(result_messages)
            self._sessions.move_to_end(session_id)
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)

        logger.info(
            "会话 %s 完成 route=%s tools=%s latency=%dms",
            session_id,
            route,
            used_tools,
            latency_ms,
        )
        return ChatResult(
            session_id=session_id,
            answer=answer,
            route=route,
            used_tools=used_tools,
            latency_ms=latency_ms,
        )


__all__ = ["ChatRecursionError", "ChatResult", "ChatRunError", "ChatService", "RECURSION_MESSAGE"]
