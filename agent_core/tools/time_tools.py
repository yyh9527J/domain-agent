"""时间工具：给模型提供"现在"这个锚点。"""

from __future__ import annotations

from datetime import datetime

from agent_core.tools.registry import ToolSpec

WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]


def get_current_datetime() -> str:
    now = datetime.now()
    return f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}，星期{WEEKDAYS[now.weekday()]}"


SPECS = [
    ToolSpec(
        name="get_current_datetime",
        description=(
            "返回当前本地日期、时间和星期。当用户询问今天几号、现在几点、星期几，"
            "或问题需要以当前时间为基准（如判断是否逾期、距考试还有几天）时使用。"
        ),
        parameters={"type": "object", "properties": {}, "required": []},
        handler=get_current_datetime,
    ),
]

__all__ = ["SPECS", "get_current_datetime"]
