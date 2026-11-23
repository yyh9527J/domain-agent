"""知识库检索：文本切片 + bge-m3 向量相似度。

模型懒加载（第一次真正检索时才加载），避免只查数据库时白白初始化几百 MB 权重。
切片与向量按文件签名 (路径, mtime, size) 做 LRU 缓存，文件改动后自动失效。
"""

from __future__ import annotations

import os
import threading
from collections import OrderedDict
from pathlib import Path

import numpy

from agent_core.config import get_settings
from agent_core.core.chunking import Chunk, split_chunks
from agent_core.core.paths import WorkspacePathError, resolve_workspace_path
from agent_core.domain import get_domain
from agent_core.logging_setup import get_logger
from agent_core.tools.registry import ToolSpec

logger = get_logger(__name__)

_model = None
_model_lock = threading.Lock()

_cache: OrderedDict[tuple[str, int, int], tuple[list[Chunk], numpy.ndarray | None]] = OrderedDict()
_cache_lock = threading.Lock()


def get_model():
    """懒加载句向量模型；HF 离线变量必须在 import sentence_transformers 之前设置。"""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
                os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                from sentence_transformers import SentenceTransformer

                settings = get_settings()
                logger.info("加载向量模型 %s（首次检索会稍慢）", settings.kb_model_name)
                _model = SentenceTransformer(settings.kb_model_name)
    return _model


def clear_kb_cache() -> None:
    """测试或文件热更新时手动清空缓存。"""
    with _cache_lock:
        _cache.clear()


def _load_chunks(path: Path) -> tuple[list[Chunk], numpy.ndarray | None]:
    settings = get_settings()
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)

    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]

    with open(path, encoding="UTF-8") as file:
        lines = file.readlines()

    chunks = split_chunks(lines, settings.kb_chunk_size, settings.kb_chunk_overlap)
    embeddings = None
    if chunks:
        embeddings = get_model().encode(
            [chunk.content for chunk in chunks],
            normalize_embeddings=True,
        )

    with _cache_lock:
        _cache[key] = (chunks, embeddings)
        while len(_cache) > settings.kb_cache_size:
            _cache.popitem(last=False)
    return chunks, embeddings


def ask_knowledge_base(question: str, file_path: str, top_k: int = 3) -> str:
    try:
        real_path = resolve_workspace_path(file_path)
    except WorkspacePathError as exc:
        return f"检索失败：{exc}"

    try:
        chunks, embeddings = _load_chunks(real_path)
    except Exception as exc:  # noqa: BLE001
        return f"读取文件失败：{exc}"

    if not chunks:
        return "文档内容为空，无法检索"

    top_k = max(1, int(top_k))
    question_embedding = get_model().encode([question], normalize_embeddings=True)[0]
    similarities = numpy.dot(embeddings, question_embedding)
    top_indices = numpy.argsort(similarities)[::-1]

    min_similarity = get_settings().min_similarity
    selected = [int(index) for index in top_indices if float(similarities[index]) >= min_similarity][:top_k]
    if not selected:
        # 全部低于阈值时至少返回最相关的一段，避免答非所问地空手而归
        selected = [int(top_indices[0])]

    results = [chunks[index].format(rank, float(similarities[index])) for rank, index in enumerate(selected, 1)]
    return f"相关片段如下（文件：{real_path}）：\n\n" + "\n\n".join(results)


def _knowledge_description() -> str:
    base = (
        "对本地文档做切片和语义检索，返回与问题最相关的若干片段（带相似度和行号出处）。"
        "适用于总结文档主题、查找具体条款、确认流程或时间等信息。"
        "凡是「文档里写了什么」类问题，必须优先使用本工具，不要先整文件读取。"
        "需要提供 question 和 file_path。"
    )
    hint = get_domain().hint("ask_knowledge_base")
    return f"{base}{hint}" if hint else base


SPECS = [
    ToolSpec(
        name="ask_knowledge_base",
        description=_knowledge_description(),
        parameters={
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "用户的具体问题"},
                "file_path": {"type": "string", "description": "文档的完整路径或文件名"},
                "top_k": {"type": "integer", "description": "返回的片段数量，默认 3"},
            },
            "required": ["question", "file_path"],
        },
        handler=ask_knowledge_base,
    ),
]

__all__ = ["SPECS", "ask_knowledge_base", "clear_kb_cache", "get_model"]
