"""消息处理测试：历史裁剪与工具提取。"""

from __future__ import annotations

from types import SimpleNamespace

from agent_core.core.messages import (
    extract_used_tools,
    get_final_answer,
    get_last_user_question,
    trim_messages,
)

SYSTEM = {"role": "system", "content": "system"}
HUMAN = {"role": "user", "content": "问题"}


def ai_with_tools(*names: str) -> SimpleNamespace:
    return SimpleNamespace(type="ai", content="", tool_calls=[{"name": name} for name in names])


def test_trim_keeps_system_and_recent_messages() -> None:
    history = [SYSTEM] + [{"role": "user", "content": f"q{i}"} for i in range(10)]
    trimmed = trim_messages(history, max_messages=3)
    assert trimmed[0] is SYSTEM
    assert len(trimmed) == 4
    assert trimmed[-1]["content"] == "q9"


def test_trim_drops_orphan_tool_message() -> None:
    ai = ai_with_tools("query_database")
    tool = SimpleNamespace(type="tool", content="ok")
    history = [SYSTEM, HUMAN, ai, tool, SimpleNamespace(type="ai", content="答案")]

    trimmed = trim_messages(history, max_messages=2)
    assert trimmed[0] is SYSTEM
    assert trimmed[1].type == "ai"


def test_trim_falls_back_to_last_user_message() -> None:
    tool = SimpleNamespace(type="tool", content="ok")
    history = [SYSTEM, HUMAN, tool]
    trimmed = trim_messages(history, max_messages=1)
    assert trimmed == [SYSTEM, HUMAN]


def test_extract_used_tools_is_deduplicated_and_ordered() -> None:
    messages = [
        ai_with_tools("get_database_table", "query_database"),
        SimpleNamespace(type="tool", content="rows"),
        ai_with_tools("query_database", "get_current_datetime"),
        {"role": "ai", "tool_calls": [{"name": "query_database"}]},
    ]
    assert extract_used_tools(messages) == ["get_database_table", "query_database", "get_current_datetime"]


def test_get_last_user_question_and_final_answer() -> None:
    messages = [SYSTEM, {"role": "user", "content": "第一个"}, {"role": "user", "content": "第二个"}]
    assert get_last_user_question(messages) == "第二个"
    assert get_final_answer(messages) == "第二个"
    assert get_last_user_question([SYSTEM]) == ""
