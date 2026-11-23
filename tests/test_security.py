"""SQL 只读守卫测试。"""

from __future__ import annotations

import pytest

from agent_core.core.security import check_sql, mask_sensitive, strip_sql_comments


def test_select_and_with_are_allowed() -> None:
    assert check_sql("SELECT * FROM student") == ""
    assert check_sql("  WITH t AS (SELECT 1) SELECT * FROM t  ") == ""
    assert check_sql("SELECT 1;") == ""


def test_empty_sql_is_rejected() -> None:
    assert "不能为空" in check_sql("   ")


def test_multiple_statements_are_rejected() -> None:
    assert "一次只能执行一条" in check_sql("SELECT 1; SELECT 2")


@pytest.mark.parametrize(
    "sql",
    [
        "SHOW TABLES",
        "INSERT INTO student VALUES (1)",
        "UPDATE student SET name = 'x'",
        "DELETE FROM student",
        "DROP TABLE student",
        "TRUNCATE student",
        "CREATE TABLE t (id INT)",
        "SELECT * FROM information_schema.tables",
        "SELECT LOAD_FILE('/etc/passwd')",
        "SELECT SLEEP(3)",
        "SELECT * FROM student FOR UPDATE",
    ],
)
def test_dangerous_statements_are_rejected(sql: str) -> None:
    assert check_sql(sql) != ""


def test_comments_are_stripped_before_checking() -> None:
    assert strip_sql_comments("SELECT 1 -- delete") == "SELECT 1  "
    assert check_sql("SELECT * FROM student -- DELETE FROM student") == ""
    assert check_sql("/* drop table x */ SELECT 1") == ""


def test_password_is_masked_in_logs() -> None:
    masked = mask_sensitive({"host": "localhost", "password": "123456", "api_key": "sk-x"})
    assert masked == {"host": "localhost", "password": "******", "api_key": "******"}
    assert mask_sensitive({"nested": {"password": "123456"}}) == {"nested": {"password": "123456"}}
