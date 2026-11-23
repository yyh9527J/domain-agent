"""MySQL 只读查询与多连接管理。

DatabaseManager 负责保存命名连接、测试连通性后再切换；
查询入口一律先过 `check_sql` 只读守卫，再执行并截断结果。
"""

from __future__ import annotations

import threading
from typing import Any

import pymysql

from agent_core.config import Settings, get_settings
from agent_core.core.results import format_query_result
from agent_core.core.security import check_sql
from agent_core.domain import get_domain
from agent_core.logging_setup import get_logger
from agent_core.tools.registry import ToolSpec

logger = get_logger(__name__)


class DatabaseManager:
    """进程内的数据库连接配置表（不缓存连接，每次查询新建、用完即关）。"""

    def __init__(self, default_config: dict[str, Any], ssl_disabled: bool = False) -> None:
        self._connections: dict[str, dict[str, Any]] = {"default": dict(default_config)}
        self._current = "default"
        self._ssl_disabled = ssl_disabled
        self._lock = threading.RLock()

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> DatabaseManager:
        settings = settings or get_settings()
        return cls(settings.db_config(), ssl_disabled=settings.db_ssl_disabled)

    @property
    def current_name(self) -> str:
        return self._current

    @property
    def config(self) -> dict[str, Any]:
        return self._connections[self._current]

    def connect(self, cursor_class, read_timeout: int = 30):
        with self._lock:
            config = dict(self.config)
        return pymysql.connect(
            **config,
            charset="utf8mb4",
            connect_timeout=5,
            read_timeout=read_timeout,
            write_timeout=read_timeout,
            cursorclass=cursor_class,
            ssl_disabled=self._ssl_disabled,
        )

    def set_connection(
        self,
        host: str,
        user: str,
        password: str,
        database: str,
        port: int = 3306,
        name: str = "default",
    ) -> str:
        candidate = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
        }
        # 先测试连接，成功后才写入配置，避免切到一个连不上的库
        try:
            conn = pymysql.connect(
                **candidate,
                charset="utf8mb4",
                connect_timeout=5,
                read_timeout=10,
                ssl_disabled=self._ssl_disabled,
            )
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT DATABASE();")
                    current = cursor.fetchone()[0]
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001 - 连接失败是预期分支
            return f"连接失败，未做任何切换：{exc}"

        with self._lock:
            self._connections[name] = candidate
            self._current = name
        return f"已切换数据库连接：{name} -> {user}@{host}:{port}/{database}（当前库：{current}）"

    def switch(self, name: str) -> str:
        with self._lock:
            if name not in self._connections:
                return f"没有名为 {name} 的连接，现有连接：{list(self._connections.keys())}"
            self._current = name
            config = self._connections[name]
        return (
            f"已切换到连接 {name}："
            f"{config['user']}@{config['host']}:{config['port']}/{config['database']}"
        )

    def connection_list(self) -> list[dict[str, Any]]:
        """返回可安全展示的连接列表（不含密码）。"""
        with self._lock:
            return [
                {
                    "name": name,
                    "host": config["host"],
                    "port": config["port"],
                    "user": config["user"],
                    "database": config["database"],
                    "current": name == self._current,
                }
                for name, config in self._connections.items()
            ]

    def describe(self) -> str:
        with self._lock:
            lines = []
            for name, config in self._connections.items():
                mark = "（当前）" if name == self._current else ""
                lines.append(
                    f"{name}{mark}：{config['user']}@{config['host']}:{config['port']}/{config['database']}"
                )
        return "已保存的数据库连接：\n" + "\n".join(lines)


_manager: DatabaseManager | None = None
_manager_lock = threading.Lock()


def get_db_manager() -> DatabaseManager:
    global _manager
    if _manager is None:
        with _manager_lock:
            if _manager is None:
                _manager = DatabaseManager.from_settings()
    return _manager


def reset_db_manager() -> None:
    """测试用：丢弃当前连接表，下次访问重新从配置创建。"""
    global _manager
    with _manager_lock:
        _manager = None


def query_database(sql: str) -> str:
    reason = check_sql(sql)
    if reason:
        return reason

    settings = get_settings()
    try:
        conn = get_db_manager().connect(pymysql.cursors.DictCursor)
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                rows = cursor.fetchmany(settings.max_result_rows + 1)
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return f"查询失败：{exc}"

    return format_query_result(rows, settings.max_result_rows, settings.max_result_chars)


def get_database_table() -> str:
    try:
        conn = get_db_manager().connect(pymysql.cursors.DictCursor)
        try:
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES;")
                tables = [list(row.values())[0] for row in cursor.fetchall()]
                schema_info = []
                for table in tables:
                    cursor.execute(f"DESCRIBE `{table}`;")
                    columns = cursor.fetchall()
                    col_strs = [f"{col['Field']}({col['Type']})" for col in columns]
                    schema_info.append(f"表{table}:\n-" + "\n - ".join(col_strs))
        finally:
            conn.close()
        return "当前数据库结构如下：\n\n" + "\n\n".join(schema_info)
    except Exception as exc:  # noqa: BLE001
        return f"获取表失败：{exc}"


def set_database_connection(
    host: str,
    user: str,
    password: str,
    database: str,
    port: int = 3306,
    name: str = "default",
) -> str:
    return get_db_manager().set_connection(host, user, password, database, port, name)


def switch_database_connection(name: str) -> str:
    return get_db_manager().switch(name)


def list_database_connections() -> str:
    return get_db_manager().describe()


def _query_description() -> str:
    hint = get_domain().hint("query_database")
    prefix = f"查询当前连接的数据库中的信息。{hint}" if hint else "查询当前连接的数据库中的信息。"
    return f"{prefix}只允许 SELECT 只读查询，结果会按行数和字符数自动截断。"


SPECS = [
    ToolSpec(
        name="query_database",
        description=_query_description(),
        parameters={
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "要执行的查询语句"}},
            "required": ["sql"],
        },
        handler=query_database,
    ),
    ToolSpec(
        name="get_database_table",
        description=(
            "返回当前数据库中所有表的表名，以及每张表的字段名和字段类型（SHOW TABLES + DESCRIBE）。"
            "在编写 SQL 之前，或不确定某张表、某个字段是否存在时，必须先调用此工具。"
            "注意：该工具只返回表结构，不返回任何业务数据；获取结构后应结合 query_database 查数据。"
        ),
        parameters={"type": "object", "properties": {}, "required": []},
        handler=get_database_table,
    ),
    ToolSpec(
        name="set_database_connection",
        description=(
            "切换要查询的 MySQL 数据库连接，并把它保存为一个命名连接。"
            "当用户提出连接或查询其他数据库，并给出主机、用户名、密码、库名时使用；"
            "只有测试连接成功才会切换。用户未给出连接信息时不要凭空猜测，应先向用户询问。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "host": {"type": "string", "description": "数据库主机地址，如 localhost 或 192.168.1.10"},
                "port": {"type": "integer", "description": "端口号，默认 3306"},
                "user": {"type": "string", "description": "数据库用户名"},
                "password": {"type": "string", "description": "数据库密码"},
                "database": {"type": "string", "description": "数据库名"},
                "name": {"type": "string", "description": "给这条连接起的别名，方便以后切换，默认 default"},
            },
            "required": ["host", "user", "password", "database"],
        },
        handler=set_database_connection,
    ),
    ToolSpec(
        name="switch_database_connection",
        description=(
            "切换到之前已保存的某个命名数据库连接。用户说「切回学校库」「用刚才那个库」时使用；"
            "不确定有哪些连接时先调用 list_database_connections。"
        ),
        parameters={
            "type": "object",
            "properties": {"name": {"type": "string", "description": "连接的别名"}},
            "required": ["name"],
        },
        handler=switch_database_connection,
    ),
    ToolSpec(
        name="list_database_connections",
        description=(
            "列出当前进程内已保存的所有数据库连接（别名、主机、端口、库名和当前连接），"
            "不连接数据库也不返回任何业务数据。"
        ),
        parameters={"type": "object", "properties": {}, "required": []},
        handler=list_database_connections,
    ),
]

__all__ = [
    "SPECS",
    "DatabaseManager",
    "get_database_table",
    "get_db_manager",
    "list_database_connections",
    "query_database",
    "reset_db_manager",
    "set_database_connection",
    "switch_database_connection",
]
