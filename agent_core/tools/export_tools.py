"""CSV 导出工具：只读查询结果落盘，限制最大行数。"""

from __future__ import annotations

import csv
import os

import pymysql

from agent_core.config import get_settings
from agent_core.core.paths import WorkspacePathError, resolve_workspace_path
from agent_core.core.security import check_sql
from agent_core.tools.db_tools import get_db_manager
from agent_core.tools.registry import ToolSpec


def export_query_to_csv(sql: str, output_path: str) -> str:
    reason = check_sql(sql)
    if reason:
        return reason

    try:
        real_path = resolve_workspace_path(output_path)
    except WorkspacePathError as exc:
        return f"导出失败：{exc}"

    real_path_str = str(real_path)
    if not real_path_str.lower().endswith(".csv"):
        real_path_str += ".csv"

    settings = get_settings()
    try:
        conn = get_db_manager().connect(pymysql.cursors.Cursor)
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                rows = cursor.fetchmany(settings.max_export_rows + 1)
                columns = [item[0] for item in cursor.description] if cursor.description else []
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return f"导出失败：{exc}"

    truncated = len(rows) > settings.max_export_rows
    rows = rows[: settings.max_export_rows]

    try:
        os.makedirs(os.path.dirname(real_path_str) or ".", exist_ok=True)
        # utf-8-sig 让 Excel 直接打开不乱码
        with open(real_path_str, "w", encoding="UTF-8-sig", newline="") as file:
            writer = csv.writer(file)
            if columns:
                writer.writerow(columns)
            writer.writerows(rows)
    except Exception as exc:  # noqa: BLE001
        return f"写入 CSV 失败：{exc}"

    if truncated:
        return f"已导出前 {len(rows)} 行到 {real_path_str}（超出上限，结果已截断）"
    return f"已导出 {len(rows)} 行到 {real_path_str}"


SPECS = [
    ToolSpec(
        name="export_query_to_csv",
        description=(
            "执行一条只读 SELECT 并把结果导出为 CSV 文件，适合用户要求「导出/保存成表格」时使用。"
            "output_path 必须是工作目录内的路径，未带 .csv 会自动补上。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "要导出的查询语句，必须是 SELECT"},
                "output_path": {"type": "string", "description": "导出的 CSV 路径，如 exports/students.csv"},
            },
            "required": ["sql", "output_path"],
        },
        handler=export_query_to_csv,
    ),
]

__all__ = ["SPECS", "export_query_to_csv"]
