"""集中式配置。

所有可变参数都从环境变量 / .env 读取，代码里不再散落魔法数字。
使用 `get_settings()` 获取单例，测试中可调用 `get_settings.cache_clear()` 重置。
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """项目配置，字段名与环境变量名一一对应（不区分大小写）。"""

    model_config = SettingsConfigDict(extra="ignore", env_file_encoding="utf-8")

    # 大模型
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    deepseek_base_url: str = "https://api.deepseek.com"

    # 数据库
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = "123456"
    db_name: str = "school"
    # 部分本地 MySQL 的 TLS 握手会直接断开，可关闭 SSL（生产环境请按需开启）
    db_ssl_disabled: bool = False

    # 工作目录（文件工具的安全边界）
    agent_workspace_root: Path = PROJECT_ROOT

    # 领域包：领域名对应 domains/<name>/domain.yaml
    agent_domain: str = "general"
    domains_dir: Path = PROJECT_ROOT / "domains"

    # 图执行与会话
    recursion_limit: int = 25
    max_history_messages: int = 20
    max_session_count: int = 200
    log_level: str = "INFO"

    # HTTP 服务
    service_api_key: str = ""
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # 查询结果限制
    max_result_rows: int = 200
    max_result_chars: int = 4000
    max_export_rows: int = 5000

    # 知识库检索
    kb_model_name: str = "BAAI/bge-m3"
    kb_chunk_size: int = 300
    kb_chunk_overlap: int = 50
    kb_cache_size: int = 8
    min_similarity: float = 0.3

    # 单文件读取的字符上限
    max_file_chars: int = 2000
    # Web 端「分析文件」注入上下文的字符上限
    max_analyze_chars: int = 12000
    # 关键词检索最多返回的命中块数
    max_keyword_hits: int = 5

    @field_validator("agent_workspace_root", mode="before")
    @classmethod
    def _default_root(cls, value: object) -> object:
        # .env 里留空时回退到项目根目录
        if value is None or (isinstance(value, str) and not value.strip()):
            return PROJECT_ROOT
        return value

    @field_validator("agent_workspace_root", mode="after")
    @classmethod
    def _resolve_root(cls, value: Path) -> Path:
        return Path(os.path.realpath(value))

    @field_validator("domains_dir", mode="before")
    @classmethod
    def _default_domains_dir(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return PROJECT_ROOT / "domains"
        return value

    @field_validator("domains_dir", mode="after")
    @classmethod
    def _resolve_domains_dir(cls, value: Path) -> Path:
        return Path(os.path.realpath(value))

    @field_validator("agent_domain", mode="after")
    @classmethod
    def _strip_domain(cls, value: str) -> str:
        return value.strip() or "campus"

    @field_validator("log_level", mode="after")
    @classmethod
    def _upper_level(cls, value: str) -> str:
        return value.upper()

    @field_validator("max_history_messages", "max_session_count")
    @classmethod
    def _positive(cls, value: int) -> int:
        return max(1, value)

    def db_config(self) -> dict:
        """当前默认数据库连接的配置字典。"""
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_user,
            "password": self.db_password,
            "database": self.db_name,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """读取 .env（可用 AGENT_ENV_FILE 指定其他文件）并返回配置单例。"""
    env_file = os.getenv("AGENT_ENV_FILE")
    if env_file and Path(env_file).is_file():
        return Settings(_env_file=env_file)
    return Settings(_env_file=PROJECT_ROOT / ".env")


__all__ = ["PROJECT_ROOT", "Settings", "get_settings"]
