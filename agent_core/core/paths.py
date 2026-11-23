"""工作目录内的路径解析（防止目录穿越）。"""

from __future__ import annotations

import os
from pathlib import Path

from agent_core.config import get_settings


class WorkspacePathError(ValueError):
    """路径为空或越出工作目录时抛出。"""


def workspace_root() -> Path:
    return Path(get_settings().agent_workspace_root)


def resolve_workspace_path(path: str | os.PathLike[str], root: Path | None = None) -> Path:
    """把相对路径补全到工作目录下，并校验真实路径没有越界。

    - 相对路径按工作目录解析；
    - 使用 realpath 解析软链接后再比较，避免 `../` 或符号链接绕过；
    - 只允许等于工作目录或位于其子目录中。
    """
    if path is None or str(path).strip() == "":
        raise WorkspacePathError("路径不能为空")

    base = Path(os.path.realpath(root or workspace_root()))
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate

    real_path = Path(os.path.realpath(candidate))
    if real_path != base and base not in real_path.parents:
        raise WorkspacePathError(f"出于安全考虑，只允许访问工作目录 {base} 内的文件")
    return real_path


def display_path(path: Path) -> str:
    """日志里使用相对路径，避免把本机绝对路径写得到处都是。"""
    try:
        return str(path.relative_to(workspace_root()))
    except ValueError:
        return str(path)


__all__ = ["WorkspacePathError", "display_path", "resolve_workspace_path", "workspace_root"]
