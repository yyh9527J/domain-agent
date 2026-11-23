"""提示词模板。

与行业无关的骨架放在这里；行业相关的措辞由领域包提供。
"""

from agent_core.domain import get_domain

ROUTE_PROMPT = """你是一个意图分类器。请判断用户问题属于哪一类，只输出一个词：
数据库：{database}
文档：{knowledge}
闲聊：{chat}
用户问题：{question}
分类："""

PLAN_PROMPT = """你是一个任务规划助手。请针对用户问题，给出简洁的执行计划（3步以内）。只输出计划本身，不要回答问题。用户问题：{question}计划："""

REFUSE_PROMPT = """用户提出了可能修改数据库或越权的请求：{question}
请礼貌拒绝，并说明本助手只支持只读的 SELECT 查询，不能执行增删改、建表删表、权限变更等操作。
如果用户其实只是想查数据，可以建议改成查询类的问题。"""

PLAN_REMINDER = "请严格参考以下执行计划来决定是否调用工具、以及如何回答：\n{plan}"


def build_route_prompt(question: str) -> str:
    routing = get_domain().routing
    return ROUTE_PROMPT.format(
        database=routing.database,
        knowledge=routing.knowledge,
        chat=routing.chat,
        question=question,
    )


def system_prompt() -> str:
    return get_domain().system_prompt


__all__ = ["PLAN_PROMPT", "PLAN_REMINDER", "REFUSE_PROMPT", "ROUTE_PROMPT", "build_route_prompt", "system_prompt"]
