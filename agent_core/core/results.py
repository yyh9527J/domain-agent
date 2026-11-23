"""查询结果的截断与序列化。

行数、字符数双上限，避免一次查询把整个上下文窗口打满。
"""

from __future__ import annotations

import json
from typing import Any

EMPTY_RESULT_TEXT = "查询成功，但没有找到数据"
TRUNCATED_SUFFIX = "\n...（结果过长，已截断）"


def truncate_rows(rows: list[Any], max_rows: int) -> tuple[list[Any], bool]:
    """截断行数，返回 (保留的行, 是否发生截断)。"""
    truncated = len(rows) > max_rows
    return rows[:max_rows], truncated


def truncate_text(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return text[:max_chars] + TRUNCATED_SUFFIX


def format_query_result(rows: list[dict] | None, max_rows: int, max_chars: int) -> str:
    """把查询结果序列化为给模型看的文本，行为与原实现保持一致。"""
    if not rows:
        return EMPTY_RESULT_TEXT

    rows, truncated = truncate_rows(list(rows), max_rows)
    text = json.dumps(rows, ensure_ascii=False, default=str)
    if len(text) > max_chars:
        text = text[:max_chars] + TRUNCATED_SUFFIX
    if truncated:
        text += f"\n（仅返回前 {max_rows} 行，如需更多请缩小查询范围）"
    return text


__all__ = [
    "EMPTY_RESULT_TEXT",
    "TRUNCATED_SUFFIX",
    "format_query_result",
    "truncate_rows",
    "truncate_text",
]
