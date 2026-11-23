"""配置测试。"""

from __future__ import annotations

import os
from pathlib import Path

from agent_core.config import PROJECT_ROOT, Settings


def test_empty_workspace_root_falls_back_to_project_root() -> None:
    settings = Settings(agent_workspace_root="")
    assert settings.agent_workspace_root == Path(os.path.realpath(PROJECT_ROOT))


def test_limits_are_positive() -> None:
    settings = Settings(max_history_messages=0, max_session_count=-5)
    assert settings.max_history_messages == 1
    assert settings.max_session_count == 1


def test_db_config_keys() -> None:
    config = Settings().db_config()
    assert set(config) == {"host", "port", "user", "password", "database"}
