"""
真实 Agent 评测入口（端到端闭环）

对每条数据库确定性用例，真实调用 run_deep_agent() 拿到最终回答，
再交给 DeepEval 裁判（GEval 事实正确性，锚定 golden_fact）打分。

与 test_db_eval.py 的区别：
- test_db_eval.py 用「手写的 actual_output」离线演示裁判能力（快、无成本）
- 本脚本真跑 agent，结果才是对你系统的真实评测（慢、有 token/工具成本）

运行方式（项目根目录）：
    .venv/bin/python -m evaluation.run_agent_eval [case_id ...]

示例：
    # 只跑一条（先验证闭环）
    .venv/bin/python -m evaluation.run_agent_eval db-001-buprofen-stock
    # 跑全部 DB 用例
    .venv/bin/python -m evaluation.run_agent_eval
"""

import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.agent.main_agent import run_deep_agent
from evaluation.datasets.db_cases import DB_CASES
from evaluation.judge import judge_model

REPORTS_DIR = Path(__file__).parent / "reports"


# GEval：事实正确性（锚定 golden_fact）
factual_correctness = GEval(
    name="Factual Correctness",
    criteria=(
        "判断「实际输出」中的关键事实/数字是否与「期望输出」一致。"
        "期望输出即标准答案。若实际输出中的数字与期望输出不符，"
        "或编造了期望输出之外的关键数字，则判定为事实错误。"
    ),
    evaluation_steps=[
        "提取「实际输出」中出现的所有关键数字和事实表述",
        "将这些数字与「期望输出」（标准答案）对比",
        "若任一关键数字与期望输出不符，判为事实错误（低分）",
        "若关键数字完全一致，判为正确（高分）",
        "输出 0 到 1 之间的分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)


async def run_one(case: dict) -> dict:
    """真实跑一个用例，返回评测结果。"""
    session_id = f"eval_{case['id']}"
    started = time.time()

    # 真实执行 agent（会触发 DB/网络等工具，耗时与成本取决于题目）
    output = await run_deep_agent(case["query"], session_id)
    elapsed = time.time() - started

    tc = LLMTestCase(
        input=case["query"],
        actual_output=output or "",
        expected_output=case["golden_fact"],
    )

    factual_correctness.measure(tc)

    return {
        "id": case["id"],
        "query": case["query"],
        "golden_fact": case["golden_fact"],
        "actual_output": output,
        "score": factual_correctness.score,
        "passed": factual_correctness.success,
        "reason": factual_correctness.reason,
        "elapsed_seconds": round(elapsed, 2),
    }


async def main(case_ids: list[str]):
    cases = DB_CASES if not case_ids else [c for c in DB_CASES if c["id"] in case_ids]
    if not cases:
        print(f"未找到匹配用例：{case_ids}")
        sys.exit(1)

    print(f"开始评测 {len(cases)} 条用例，真实调用 run_deep_agent ...\n")

    results = []
    for case in cases:
        print(f"=== 运行 {case['id']}: {case['query']} ===")
        result = await run_one(case)
        results.append(result)
        print(f"  score={result['score']}, passed={result['passed']}")
        print(f"  reason={result['reason']}")
        print(f"  耗时 {result['elapsed_seconds']}s\n")

    # 落盘报告
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = REPORTS_DIR / f"agent_eval_{ts}.json"
    report_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 汇总
    passed = sum(1 for r in results if r["passed"])
    print(f"========== 汇总 ==========")
    print(f"通过 {passed}/{len(results)} 条")
    for r in results:
        mark = "✅" if r["passed"] else "❌"
        print(f"  {mark} {r['id']}: score={r['score']}")
    print(f"\n报告已保存: {report_path}")


if __name__ == "__main__":
    args = sys.argv[1:]
    asyncio.run(main(args))
