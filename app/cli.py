"""命令行入口，保留原项目的交互体验。

运行：
    python -m app.cli
或安装后：
    domain-agent
"""

from __future__ import annotations

from agent_core.chat import ChatRecursionError, ChatRunError, ChatService
from agent_core.domain import get_domain
from agent_core.logging_setup import setup_logging


def main() -> int:
    setup_logging()
    domain = get_domain()
    service = ChatService()
    session_id: str | None = None

    print(f"{domain.display_name}（领域：{domain.name}）")
    print("输入 quit 或 exit 结束对话；/reset 清空当前会话")
    while True:
        try:
            user_input = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出")
            return 0

        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit"}:
            print("已退出")
            return 0
        if user_input == "/reset":
            if session_id:
                service.reset(session_id)
            session_id = None
            print("已清空会话")
            continue

        try:
            result = service.chat(user_input, session_id)
        except ChatRecursionError as exc:
            print(f"助手：{exc}")
            continue
        except (ChatRunError, ValueError) as exc:
            print(f"助手：执行出错：{exc}")
            continue

        session_id = result.session_id
        print("助手：", result.answer)
        if result.used_tools:
            print(f"（路由：{result.route}；工具：{', '.join(result.used_tools)}；{result.latency_ms}ms）")


if __name__ == "__main__":
    raise SystemExit(main())
