"""统一日志配置。

格式里带 request_id，方便把一次 HTTP 请求内的路由、工具调用日志串起来。
"""

from __future__ import annotations

import logging
import sys
import uuid
from contextvars import ContextVar

from agent_core.config import get_settings

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_FORMAT = "%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s"
_DATE_FORMAT = "%H:%M:%S"


class RequestIdFilter(logging.Filter):
    """把 contextvar 中的 request_id 注入每条日志记录。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def new_request_id() -> str:
    return uuid.uuid4().hex[:8]


def bind_request_id(value: str | None = None) -> str:
    """绑定当前上下文的 request_id（返回实际使用的值）。"""
    value = value or new_request_id()
    request_id_var.set(value)
    return value


def setup_logging(level: str | None = None) -> None:
    """初始化根 logger，重复调用不会叠加 handler。"""
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT))
    handler.addFilter(RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel((level or settings.log_level).upper())

    # 第三方库日志通常很吵，除非需要排查，否则统一压到 WARNING
    for noisy in (
        "httpx",
        "httpcore",
        "urllib3",
        "openai",
        "sentence_transformers",
        "transformers",
        "huggingface_hub",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


__all__ = ["bind_request_id", "get_logger", "new_request_id", "request_id_var", "setup_logging"]
