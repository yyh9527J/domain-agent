"""文本切片：按字符数累计切片，并保留行号与固定重叠。

切分逻辑是纯函数，不依赖向量模型，方便单测。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    """文档片段：start_line / end_line 都是 1 基、闭区间。"""

    start_line: int
    end_line: int
    content: str

    def format(self, rank: int, similarity: float) -> str:
        return (
            f"【片段{rank}｜相似度 {similarity:.2f}｜第{self.start_line}-{self.end_line}行】\n"
            f"{self.content}"
        )


def split_chunks(
    lines: list[str],
    chunk_chars: int = 300,
    overlap_chars: int = 50,
) -> list[Chunk]:
    """把按行读取的文本切成若干块。

    - 每块累计约 chunk_chars 个字符；
    - 相邻块之间回退约 overlap_chars 个字符，避免语义被硬切断；
    - 记录每块对应的 1 基行号范围，便于引用原文。
    """
    if not lines:
        return []

    chunks: list[Chunk] = []
    start = 0
    total = len(lines)

    while start < total:
        end = start
        length = 0
        while end < total and length < chunk_chars:
            length += len(lines[end])
            end += 1

        content = "".join(lines[start:end]).strip()
        if content:
            chunks.append(Chunk(start_line=start + 1, end_line=end, content=content))

        if end >= total:
            break

        # 从已包含的尾部回退，制造重叠；至少前进一行，避免死循环
        back_end = end
        back_length = 0
        while back_end - 1 > start and back_length < overlap_chars:
            back_end -= 1
            back_length += len(lines[back_end])
        start = back_end

    return chunks


__all__ = ["Chunk", "split_chunks"]
