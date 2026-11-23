"""大模型客户端（OpenAI 兼容接口，默认 DeepSeek）。

懒加载 + 缓存：import 本模块不会创建网络客户端，也不会因为没配 key 就报错。
"""

from __future__ import annotations

from functools import lru_cache

from langchain_openai import ChatOpenAI

from agent_core.config import get_settings
from agent_core.logging_setup import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    settings = get_settings()
    if not settings.deepseek_api_key:
        logger.warning("未配置 DEEPSEEK_API_KEY，调用模型时会失败")
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key or "not-configured",
        base_url=settings.deepseek_base_url,
    )


@lru_cache(maxsize=1)
def get_llm_with_tools() -> ChatOpenAI:
    """绑定工具后的模型；首次调用时才导入工具注册表，避免循环依赖。"""
    from agent_core.tools import OPENAI_TOOLS

    return get_llm().bind_tools(OPENAI_TOOLS)


def reset_llm_cache() -> None:
    get_llm.cache_clear()
    get_llm_with_tools.cache_clear()


__all__ = ["get_llm", "get_llm_with_tools", "reset_llm_cache"]
