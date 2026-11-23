"""会话服务测试：用假图替代真实模型，验证多轮、裁剪、错误映射。"""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage
from langgraph.errors import GraphRecursionError

from agent_core.chat import RECURSION_MESSAGE, ChatRecursionError, ChatService


class FakeGraph:
    """记录每次入参，直接返回一条固定回答。"""

    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.error = error

    def invoke(self, payload: dict, config: dict) -> dict:
        self.calls.append({"payload": payload, "config": config})
        if self.error is not None:
            raise self.error
        messages = [*payload["messages"], AIMessage(content="固定回答")]
        return {"messages": messages, "route": "chat", "plan": ""}


def content_of(message: object) -> str | None:
    if isinstance(message, dict):
        return message.get("content")
    return getattr(message, "content", None)


def test_chat_creates_session_and_returns_answer() -> None:
    fake = FakeGraph()
    service = ChatService(runner=fake, max_history_messages=10, max_sessions=2)

    result = service.chat("你好")

    assert result.session_id
    assert result.answer == "固定回答"
    assert result.route == "chat"
    assert result.used_tools == []
    assert fake.calls[0]["config"]["recursion_limit"] > 0


def test_multi_turn_reuses_history() -> None:
    fake = FakeGraph()
    service = ChatService(runner=fake, max_history_messages=10)

    first = service.chat("第一问")
    service.chat("第二问", first.session_id)

    second_messages = fake.calls[1]["payload"]["messages"]
    assert any(content_of(m) == "第一问" for m in second_messages)
    assert any(content_of(m) == "固定回答" for m in second_messages)


def test_history_is_trimmed() -> None:
    fake = FakeGraph()
    service = ChatService(runner=fake, max_history_messages=2)

    session_id = service.chat("第一问").session_id
    service.chat("第二问", session_id)
    service.chat("第三问", session_id)

    messages = fake.calls[2]["payload"]["messages"]
    # system + 最近 2 条
    assert len(messages) == 3


def test_reset_and_lru_eviction() -> None:
    service = ChatService(runner=FakeGraph(), max_sessions=2)

    ids = [service.chat(f"问{i}").session_id for i in range(3)]
    assert service.session_count == 2
    assert service.reset(ids[0]) is False
    assert service.reset(ids[2]) is True


def test_empty_message_is_rejected() -> None:
    with pytest.raises(ValueError, match="消息不能为空"):
        ChatService(runner=FakeGraph()).chat("   ")


def test_recursion_error_is_converted() -> None:
    service = ChatService(runner=FakeGraph(error=GraphRecursionError("too many")))
    with pytest.raises(ChatRecursionError, match=RECURSION_MESSAGE):
        service.chat("循环调用")
