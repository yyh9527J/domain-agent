"""领域包加载测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_core.domain import DomainError, available_domains, get_domain, load_domain
from agent_core.prompts import build_route_prompt


def test_default_domain_is_general() -> None:
    domain = get_domain()
    assert domain.name == "general"
    assert "数据与文档" in domain.display_name
    assert domain.docs_dir.is_dir()
    assert (domain.docs_dir / "README.md").is_file()
    assert domain.examples


def test_campus_domain_is_still_available() -> None:
    domain = load_domain("campus")
    assert "校园" in domain.display_name
    assert (domain.docs_dir / "校园规章制度.md").is_file()
    assert domain.eval_questions.is_file()


def test_route_prompt_is_built_from_domain_hints() -> None:
    prompt = build_route_prompt("数据库里有哪些表")
    assert "数据库" in prompt
    assert "文档" in prompt
    assert "数据库里有哪些表" in prompt


def test_available_domains_contains_examples() -> None:
    domains = available_domains()
    assert "general" in domains
    assert "campus" in domains


def test_custom_domain_can_be_loaded(tmp_path: Path) -> None:
    domain_dir = tmp_path / "ops"
    docs_dir = domain_dir / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "handbook.md").write_text("# 运维手册\n", encoding="utf-8")
    eval_file = domain_dir / "eval.json"
    eval_file.write_text('{"questions": []}', encoding="utf-8")

    (domain_dir / "domain.yaml").write_text(
        "display_name: 运维助手\n"
        "description: 面向运维知识库的助手\n"
        "system_prompt: 你是运维助手，只回答运维相关问题。\n"
        "routing:\n"
        "  database: 需要查询服务器与告警数据\n"
        "  knowledge: 需要查阅运维手册\n"
        "  chat: 闲聊\n"
        "tool_hints:\n"
        "  query_database: 常见表有 host、alert。\n"
        f"docs_dir: {docs_dir.as_posix()}\n"
        f"eval_questions: {eval_file.as_posix()}\n",
        encoding="utf-8",
    )

    domain = load_domain("ops", domains_dir=tmp_path)
    assert domain.display_name == "运维助手"
    assert domain.hint("query_database") == "常见表有 host、alert。"
    assert domain.docs_dir == docs_dir


def test_unknown_domain_is_reported() -> None:
    with pytest.raises(DomainError, match="找不到领域配置"):
        load_domain("no-such-domain")


def test_missing_system_prompt_is_rejected(tmp_path: Path) -> None:
    domain_dir = tmp_path / "broken"
    domain_dir.mkdir()
    (domain_dir / "domain.yaml").write_text("display_name: 坏配置\n", encoding="utf-8")

    with pytest.raises(DomainError, match="system_prompt"):
        load_domain("broken", domains_dir=tmp_path)


def test_braces_in_routing_are_rejected(tmp_path: Path) -> None:
    domain_dir = tmp_path / "braces"
    domain_dir.mkdir()
    (domain_dir / "domain.yaml").write_text(
        "system_prompt: 测试\n"
        "routing:\n"
        "  database: 查 {table}\n"
        "  knowledge: 查文档\n"
        "  chat: 闲聊\n",
        encoding="utf-8",
    )

    with pytest.raises(DomainError, match="花括号"):
        load_domain("braces", domains_dir=tmp_path)
