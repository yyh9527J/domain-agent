"""本地文件工具：读取、列目录、关键词检索。"""

from __future__ import annotations

import os

from agent_core.config import get_settings
from agent_core.core.paths import WorkspacePathError, resolve_workspace_path
from agent_core.tools.registry import ToolSpec


def read_local_file(file_path: str) -> str:
    try:
        real_path = resolve_workspace_path(file_path)
    except WorkspacePathError as exc:
        return f"读取文件失败：{exc}"

    try:
        with open(real_path, encoding="UTF-8") as file:
            content = file.read()
    except Exception as exc:  # noqa: BLE001 - 对外返回可读错误
        return f"读取文件失败：{exc}"

    limit = get_settings().max_file_chars
    if len(content) > limit:
        content = content[:limit] + "\n..."
    return content


def list_local_files(directory: str) -> str:
    try:
        real_path = resolve_workspace_path(directory or ".")
    except WorkspacePathError as exc:
        return f"读取目录失败：{exc}"

    try:
        if not os.path.isdir(real_path):
            return f"目录不存在：{real_path}"
        items = []
        for name in sorted(os.listdir(real_path)):
            full_path = os.path.join(real_path, name)
            if os.path.isdir(full_path):
                items.append(f"[目录] {name}")
            else:
                items.append(f"[文件] {name}（{os.path.getsize(full_path)} 字节）")
        return "\n".join(items) if items else "目录为空"
    except Exception as exc:  # noqa: BLE001
        return f"读取目录失败：{exc}"


def search_local_file(file_path: str, keyword: str, context_lines: int = 2) -> str:
    try:
        real_path = resolve_workspace_path(file_path)
    except WorkspacePathError as exc:
        return f"读取文件失败：{exc}"

    try:
        with open(real_path, encoding="UTF-8") as file:
            lines = file.readlines()
    except Exception as exc:  # noqa: BLE001
        return f"读取文件失败：{exc}"

    context_lines = max(0, int(context_lines))
    max_hits = get_settings().max_keyword_hits
    hits: list[str] = []
    for index, line in enumerate(lines):
        if keyword not in line:
            continue
        start = max(0, index - context_lines)
        end = min(len(lines), index + context_lines + 1)
        hits.append("\n".join(f"{i + 1}|{lines[i].rstrip()}" for i in range(start, end)))
        if len(hits) >= max_hits:
            break

    if not hits:
        return f"未在文件中找到关键词：{keyword}"
    return f"共找到 {len(hits)} 处匹配：\n\n" + "\n---\n".join(hits)


SPECS = [
    ToolSpec(
        name="read_local_file",
        description=(
            "读取本地文本文件的原始全文（有长度截断）。仅在以下情况使用："
            "1）用户明确要求查看原文/全文；"
            "2）ask_knowledge_base 检索后仍不够，需要核对原文；"
            "3）文件很短，不需要检索。"
            "不要用本工具回答「某项规定是什么」「文档主要讲什么」——这类应使用 ask_knowledge_base。"
            "路径必须位于工作目录内。"
        ),
        parameters={
            "type": "object",
            "properties": {"file_path": {"type": "string", "description": "文件路径"}},
            "required": ["file_path"],
        },
        handler=read_local_file,
    ),
    ToolSpec(
        name="list_local_files",
        description=(
            "列出指定目录下的文件和子目录（含文件大小）。当用户只说了文档名、不确定完整路径，"
            "或不知道目录里有哪些文档时使用；不要用它读取文件内容。目录必须位于工作目录内。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "directory": {"type": "string", "description": "要列出的目录路径，当前工作目录用 ."}
            },
            "required": ["directory"],
        },
        handler=list_local_files,
    ),
    ToolSpec(
        name="search_local_file",
        description=(
            "在本地文本文件中按关键词做精确全文匹配，返回命中行及其上下文（带行号）。"
            "适用于查找具体条款编号、某个数字、某个人名等精确信息；"
            "需要理解语义或总结文档主题时应使用 ask_knowledge_base。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "文件路径"},
                "keyword": {"type": "string", "description": "要精确匹配的关键词"},
                "context_lines": {
                    "type": "integer",
                    "description": "每处命中前后各显示多少行上下文，默认 2",
                },
            },
            "required": ["file_path", "keyword"],
        },
        handler=search_local_file,
    ),
]

__all__ = ["SPECS", "list_local_files", "read_local_file", "search_local_file"]
