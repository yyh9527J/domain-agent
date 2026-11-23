"""工具注册表测试。"""

from __future__ import annotations

from agent_core.tools import OPENAI_TOOLS, registry

EXPECTED_TOOLS = {
    "read_local_file",
    "list_local_files",
    "search_local_file",
    "query_database",
    "get_database_table",
    "set_database_connection",
    "switch_database_connection",
    "list_database_connections",
    "export_query_to_csv",
    "ask_knowledge_base",
    "get_current_datetime",
}


def test_all_expected_tools_are_registered() -> None:
    assert set(registry.names()) == EXPECTED_TOOLS
    assert len(OPENAI_TOOLS) == len(EXPECTED_TOOLS)


def test_openai_schema_shape() -> None:
    for schema in OPENAI_TOOLS:
        assert schema["type"] == "function"
        function = schema["function"]
        assert function["name"]
        assert function["description"]
        assert function["parameters"]["type"] == "object"


def test_unknown_tool_returns_readable_message() -> None:
    assert registry.execute("not_exists", {}) == "未知工具：not_exists"


def test_missing_required_argument_is_reported() -> None:
    result = registry.execute("query_database", {})
    assert result.startswith("工具参数缺失")
    assert "sql" in result


def test_tool_without_arguments_executes() -> None:
    result = registry.execute("get_current_datetime", {})
    assert result.startswith("当前时间：")
    assert "星期" in result


def test_tool_exception_is_caught() -> None:
    result = registry.execute("search_local_file", {"file_path": "not-exists.txt", "keyword": "x"})
    assert result.startswith("读取文件失败")
