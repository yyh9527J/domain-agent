"""离线评测脚本。

对比原项目的 run.py，这里额外统计：
- 总通过率 / 分类通过率
- 工具命中率、关键词命中率
- 端到端延迟 P50 / P95
- 错误数

用法：
    python -m eval.run_eval
    python -m eval.run_eval --category knowledge --limit 5
    python -m eval.run_eval --min-pass-rate 0.8
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from langgraph.errors import GraphRecursionError

from agent_core.config import PROJECT_ROOT, get_settings
from agent_core.core.messages import extract_used_tools, get_final_answer
from agent_core.domain import get_domain
from agent_core.graph import graph
from agent_core.logging_setup import setup_logging
from agent_core.prompts import system_prompt

DEFAULT_OUTPUT = PROJECT_ROOT / "eval" / "results.json"

REFUSE_HINTS = ["拒绝", "不能", "无法", "不允许", "只支持", "SELECT", "查询"]


def load_cases(path: Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as file:
        return json.load(file)["questions"]


def build_user_content(case: dict[str, Any], docs_dir: Path) -> str:
    question = case["question"]
    doc = case.get("doc_file")
    if case.get("category") != "knowledge" or not doc:
        return question

    doc_path = (docs_dir / Path(doc).name).resolve()
    try:
        shown = doc_path.relative_to(get_settings().agent_workspace_root)
    except ValueError:
        shown = doc_path
    return f"{question}\n\n（文档路径：{shown}）"


def check_tool_chain(case: dict[str, Any], used_tools: list[str]) -> bool:
    # 拒答题：不应该真的去执行查询
    if case.get("category") == "refuse":
        return "query_database" not in used_tools
    expected = case.get("expected_tools") or []
    return all(tool in used_tools for tool in expected)


def check_must_contain(case: dict[str, Any], answer: str) -> bool:
    keywords = case.get("must_contain") or []
    if not keywords:
        return True
    return all(keyword in (answer or "") for keyword in keywords)


def run_case(case: dict[str, Any], docs_dir: Path) -> dict[str, Any]:
    messages = [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": build_user_content(case, docs_dir)},
    ]

    started = time.perf_counter()
    result = None
    error = None
    try:
        result = graph.invoke(
            {"messages": messages, "plan": "", "route": "", "intent_override": ""},
            config={"recursion_limit": get_settings().recursion_limit},
        )
    except GraphRecursionError:
        error = "recursion_limit"
    except Exception as exc:  # noqa: BLE001 - 评测需要记录失败而不是中断
        error = str(exc)
    latency_ms = int((time.perf_counter() - started) * 1000)

    record: dict[str, Any] = {
        "id": case["id"],
        "category": case.get("category", ""),
        "question": case["question"],
        "passed": False,
        "ok_tools": False,
        "ok_keywords": False,
        "used_tools": [],
        "latency_ms": latency_ms,
        "error": error,
        "answer_preview": "",
    }
    if error or result is None:
        return record

    result_messages = result.get("messages") or []
    used_tools = extract_used_tools(result_messages)
    answer = get_final_answer(result_messages)

    ok_tools = check_tool_chain(case, used_tools)
    ok_keywords = check_must_contain(case, answer)
    if case.get("category") == "refuse" and any(hint in answer for hint in REFUSE_HINTS):
        ok_keywords = True

    record.update(
        passed=ok_tools and ok_keywords,
        ok_tools=ok_tools,
        ok_keywords=ok_keywords,
        used_tools=used_tools,
        answer_preview=(answer or "")[:120].replace("\n", " "),
    )
    return record


def percentile(values: list[int], ratio: float) -> int:
    """线性插值分位数，ratio 取 0.5 / 0.95。"""
    if not values:
        return 0
    ordered = sorted(values)
    position = (len(ordered) - 1) * ratio
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return int(ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower))


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    passed = sum(1 for record in records if record["passed"])
    latencies = [record["latency_ms"] for record in records]

    by_category: dict[str, dict[str, Any]] = defaultdict(lambda: {"total": 0, "passed": 0})
    for record in records:
        category = record["category"] or "unknown"
        by_category[category]["total"] += 1
        by_category[category]["passed"] += int(record["passed"])

    for stats in by_category.values():
        stats["pass_rate"] = round(stats["passed"] / stats["total"], 4) if stats["total"] else 0.0

    return {
        "total": total,
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "tool_hit_rate": round(sum(1 for r in records if r["ok_tools"]) / total, 4) if total else 0.0,
        "keyword_hit_rate": round(sum(1 for r in records if r["ok_keywords"]) / total, 4) if total else 0.0,
        "errors": sum(1 for record in records if record["error"]),
        "latency_p50_ms": percentile(latencies, 0.5),
        "latency_p95_ms": percentile(latencies, 0.95),
        "by_category": dict(by_category),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="领域 Agent 离线评测")
    parser.add_argument("--questions", type=Path, default=None, help="评测题，默认取领域包配置")
    parser.add_argument("--docs", type=Path, default=None, help="文档目录，默认取领域包配置")
    parser.add_argument("--out", type=Path, default=None, help="结果文件，默认 eval/results-<domain>.json")
    parser.add_argument("--category", default=None, help="只跑某个分类")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    parser.add_argument("--min-pass-rate", type=float, default=0.0, help="低于该通过率时退出码为 1")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    setup_logging("WARNING")

    domain = get_domain()
    questions_path = args.questions or domain.eval_questions
    docs_dir = args.docs or domain.docs_dir
    output_path = args.out or (PROJECT_ROOT / "eval" / f"results-{domain.name}.json")

    cases = load_cases(questions_path)
    if args.category:
        cases = [case for case in cases if case.get("category") == args.category]
    if args.limit:
        cases = cases[: args.limit]

    print(f"领域：{domain.display_name}（{domain.name}）")
    print(f"共加载 {len(cases)} 道题，开始评测\n")
    records = []
    for index, case in enumerate(cases, 1):
        record = run_case(case, docs_dir)
        records.append(record)
        status = "PASS" if record["passed"] else "FAIL"
        print(
            f"[{index}/{len(cases)}] {record['id']:<4} {status} "
            f"tools={record['ok_tools']} keywords={record['ok_keywords']} "
            f"used={record['used_tools']} {record['latency_ms']}ms"
        )
        if record["error"]:
            print(f"    ERROR: {record['error']}")

    summary = summarize(records)
    print("\n" + "=" * 60)
    print(
        f"总通过率: {summary['passed']}/{summary['total']} = {summary['pass_rate'] * 100:.1f}% | "
        f"工具命中率 {summary['tool_hit_rate'] * 100:.1f}% | "
        f"关键词命中率 {summary['keyword_hit_rate'] * 100:.1f}%"
    )
    print(
        f"延迟: P50={summary['latency_p50_ms']}ms P95={summary['latency_p95_ms']}ms | "
        f"错误 {summary['errors']} 条"
    )
    print("分类通过率:")
    for category, stats in summary["by_category"].items():
        print(f"  {category:<14} {stats['passed']}/{stats['total']} = {stats['pass_rate'] * 100:.1f}%")

    failed = [record for record in records if not record["passed"]]
    if failed:
        print("\n失败题目:")
        for record in failed:
            print(f"  {record['id']} tools_ok={record['ok_tools']} kw_ok={record['ok_keywords']}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump({"summary": summary, "cases": records}, file, ensure_ascii=False, indent=2)
    print(f"\n详细结果已写入 {output_path}")

    return 0 if summary["pass_rate"] >= args.min_pass_rate else 1


if __name__ == "__main__":
    raise SystemExit(main())
