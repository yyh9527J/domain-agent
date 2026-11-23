"""SQL 只读守卫与敏感信息脱敏。

设计目标：把"不允许写库"从提示词里的口头约定，变成代码里可测试的硬约束。
"""

from __future__ import annotations

import re

# (正则, 中文说明)，只用于拦截明显的写操作、系统库访问和耗时函数
SQL_DANGEROUS_PATTERNS: list[tuple[str, str]] = [
    (r"\binsert\s+into\b", "插入数据"),
    (r"\bupdate\s+\w+\s+set\b", "修改数据"),
    (r"\bdelete\s+from\b", "删除数据"),
    (r"\bdrop\s+(table|database|view|index|user)\b", "删除表或库"),
    (r"\balter\s+table\b", "修改表结构"),
    (r"\btruncate\b", "清空表"),
    (r"\bcreate\s+(table|database|view|index|user)\b", "创建对象"),
    (r"\breplace\s+into\b", "覆盖写入"),
    (r"\brename\s+table\b", "重命名表"),
    (r"\bgrant\b", "授予权限"),
    (r"\brevoke\b", "回收权限"),
    (r"\bcall\b", "调用存储过程"),
    (r"\binto\s+(outfile|dumpfile)\b", "导出文件"),
    (r"\bfor\s+update\b", "加排他锁"),
    (r"\block\s+in\s+share\s+mode\b", "加共享锁"),
    (r"\bsleep\s*\(", "延时函数"),
    (r"\bbenchmark\s*\(", "压测函数"),
    (r"\bload_file\s*\(", "读取服务器文件"),
    (r"\binformation_schema\b", "系统库"),
    (r"\bperformance_schema\b", "系统库"),
    (r"\bmysql\s*\.", "系统库"),
]

SENSITIVE_KEYS = {"password", "api_key", "apikey", "token", "secret", "authorization"}


def strip_sql_comments(sql: str) -> str:
    """去掉 /* */、-- 和 # 注释，避免用注释拼接绕过关键词检查。"""
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"#[^\n]*", " ", sql)
    return sql


def check_sql(sql: str) -> str:
    """校验只读 SQL。返回空字符串表示通过，否则返回中文拒绝原因。"""
    sql_clean = strip_sql_comments(sql or "").strip()
    if not sql_clean:
        return "错误：SQL 不能为空"

    statements = [s for s in sql_clean.split(";") if s.strip()]
    if len(statements) > 1:
        return "错误：一次只能执行一条 SELECT 语句，不允许拼接多条 SQL"

    sql_clean = statements[0].strip()
    if not re.match(r"^(select|with)\b", sql_clean, re.I):
        return "错误：目前只允许执行 SELECT 查询语句"

    lower = sql_clean.lower()
    for pattern, label in SQL_DANGEROUS_PATTERNS:
        if re.search(pattern, lower):
            return f"错误：SQL 中包含不允许的操作（{label}），只支持只读查询"
    return ""


def mask_sensitive(data: dict) -> dict:
    """复制一份参数并把密码类字段替换为星号，用于日志输出。"""
    masked = dict(data)
    for key in masked:
        if key.lower() in SENSITIVE_KEYS:
            masked[key] = "******"
    return masked


__all__ = ["SENSITIVE_KEYS", "SQL_DANGEROUS_PATTERNS", "check_sql", "mask_sensitive", "strip_sql_comments"]
