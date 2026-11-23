"""文本切片纯函数测试。"""

from __future__ import annotations

from agent_core.core.chunking import split_chunks


def test_empty_document_returns_no_chunks() -> None:
    assert split_chunks([]) == []
    assert split_chunks(["   ", "\n"]) == []


def test_short_document_keeps_line_numbers() -> None:
    chunks = split_chunks(["第一行\n", "第二行\n"])
    assert len(chunks) == 1
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 2
    assert chunks[0].content == "第一行\n第二行"


def test_long_document_is_split_with_overlap() -> None:
    lines = [f"第{i:02d}行内容\n" for i in range(1, 41)]
    chunks = split_chunks(lines, chunk_chars=60, overlap_chars=20)

    assert len(chunks) > 1
    assert chunks[0].start_line == 1
    assert chunks[-1].end_line == len(lines)
    for previous, current in zip(chunks, chunks[1:], strict=False):
        # 相邻块保留重叠：后一块起点落在前一块内部
        assert current.start_line <= previous.end_line
        assert current.content


def test_chunks_are_progressively_ordered() -> None:
    lines = ["abcdefghij\n"] * 30
    chunks = split_chunks(lines, chunk_chars=40, overlap_chars=10)
    starts = [chunk.start_line for chunk in chunks]
    assert starts == sorted(starts)
    assert all(chunk.content for chunk in chunks)
