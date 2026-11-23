"""路径安全边界测试。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from agent_core.core.paths import WorkspacePathError, resolve_workspace_path


def test_relative_path_resolves_inside_root(tmp_path: Path) -> None:
    result = resolve_workspace_path("data/a.txt", root=tmp_path)
    assert result == Path(os.path.realpath(tmp_path / "data" / "a.txt"))


def test_absolute_path_inside_root(tmp_path: Path) -> None:
    target = tmp_path / "docs" / "notice.md"
    assert resolve_workspace_path(target, root=tmp_path) == Path(os.path.realpath(target))


def test_parent_traversal_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(WorkspacePathError, match="只允许访问工作目录"):
        resolve_workspace_path("../secret.txt", root=tmp_path)


def test_sibling_directory_with_same_prefix_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    sibling = tmp_path / "root-evil"
    sibling.mkdir()
    with pytest.raises(WorkspacePathError):
        resolve_workspace_path(sibling / "x.txt", root=root)


def test_empty_path_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(WorkspacePathError, match="路径不能为空"):
        resolve_workspace_path("", root=tmp_path)
