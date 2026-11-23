"""查询结果截断测试。"""

from __future__ import annotations

from agent_core.core.results import (
    EMPTY_RESULT_TEXT,
    TRUNCATED_SUFFIX,
    format_query_result,
    truncate_rows,
    truncate_text,
)


def test_empty_result_text() -> None:
    assert format_query_result([], 200, 4000) == EMPTY_RESULT_TEXT
    assert format_query_result(None, 200, 4000) == EMPTY_RESULT_TEXT


def test_rows_are_limited() -> None:
    rows = [{"id": i} for i in range(201)]
    text = format_query_result(rows, 200, 4000)
    assert "仅返回前 200 行" in text
    assert '"id": 200' not in text


def test_text_is_truncated_by_chars() -> None:
    rows = [{"content": "x" * 5000}]
    text = format_query_result(rows, 200, 100)
    assert text.endswith(TRUNCATED_SUFFIX)
    assert len(text) == 100 + len(TRUNCATED_SUFFIX)


def test_truncate_helpers() -> None:
    kept, truncated = truncate_rows([1, 2, 3], 2)
    assert kept == [1, 2]
    assert truncated is True
    assert truncate_text("abcdef", 3) == "abc" + TRUNCATED_SUFFIX
    assert truncate_text("abc", 3) == "abc"
