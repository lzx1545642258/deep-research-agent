"""
真实 Agent 评测入口（端到端闭环，支持多类题型）

对题库中的用例真实调用 run_deep_agent() 拿到最终回答，再按题目类型
匹配对应的 DeepEval 裁判指标打分：

- db      → 事实正确性（锚定 golden_fact，抓数字幻觉）
- web     → 覆盖度/切题度（无精确标准答案，评信息覆盖面）
- ragflow → 忠实度（答案是否忠于知识库检索内容）
- report  → 完整性/结构/字数/格式（GEval 五维 rubric）

运行方式（项目根目录）：
    .venv/bin/python -m evaluation.run_agent_eval              # 跑全部题型
    .venv/bin/python -m evaluation.run_agent_eval <case_id>    # 只跑某条
    .venv/bin/python -m evaluation.run_agent_eval --category report  # 只跑某一类
"""

import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from deepeval.metrics import GEval, AnswerRelevancyMetric, FaithfulnessMetric
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.agent.main_agent import run_deep_agent
from evaluation.datasets.db_cases import DB_CASES
from evaluation.datasets.generative_cases import GENERATIVE_CASES
from evaluation.judge import judge_model

REPORTS_DIR = Path(__file__).parent / "reports"


# ---------------------------------------------------------------------------
# 各题型裁判指标
# ---------------------------------------------------------------------------

# 1. DB 题：事实正确性（锚定 golden_fact）
factual_correctness = GEval(
    name="Factual Correctness",
    criteria=(
        "判断「实际输出」中的关键事实/数字是否与「期望输出」一致。"
        "期望输出即标准答案。若数字不符或编造则判定为事实错误。"
    ),
    evaluation_steps=[
        "提取「实际输出」中的关键数字和事实表述",
        "与「期望输出」（标准答案）对比",
        "不符则低分，一致则高分，输出 0 到 1 分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)

# 2. 网络题：覆盖度/切题度（无精确答案）
web_coverage = GEval(
    name="Web Coverage",
    criteria=(
        "判断「实际输出」是否充分、全面、切题地回答了用户问题。"
        "重点看信息覆盖面：是否从多个角度（如现状、趋势、政策、竞争等）展开，"
        "而不是只给单一或片面的信息。"
    ),
    evaluation_steps=[
        "判断回答是否切题（不跑题、不答非所问）",
        "判断信息覆盖是否全面（是否涉及问题的多个关键方面）",
        "判断是否给出实质性内容而非空泛套话",
        "输出 0 到 1 分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)

# 3. RAGFlow 题：忠实度（答案忠于知识库检索内容）
rag_faithfulness = GEval(
    name="RAG Faithfulness",
    criteria=(
        "判断「实际输出」是否忠实于知识库检索到的内容，"
        "而不是凭空编造或引入检索内容之外的虚假信息。"
    ),
    evaluation_steps=[
        "判断回答是否基于检索到的知识库内容展开",
        "判断是否存在明显的编造或与知识库无关的虚假陈述",
        "若回答含糊其辞或明显是通用知识而非知识库内容，酌情降分",
        "输出 0 到 1 分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)

# 4. 报告题：完整性/结构/字数/格式（五维 rubric）
report_quality = GEval(
    name="Report Quality",
    criteria=(
        "判断生成的调研报告是否达标：内容完整、结构清晰、满足字数要求、"
        "格式正确（Markdown/PDF），且结论有据可依。"
    ),
    evaluation_steps=[
        "检查内容完整性：是否覆盖了问题要求的主题要点",
        "检查结构：是否有引言/正文/结论等清晰结构",
        "检查字数：是否达到题目要求的最低字数",
        "检查格式：是否正确生成指定格式（Markdown/PDF）",
        "检查依据：结论是否基于实际检索/查询的数据",
        "输出 0 到 1 分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)

_CATEGORY_METRIC = {
    "db": factual_correctness,
    "web": web_coverage,
    "ragflow": rag_faithfulness,
    "report": report_quality,
}


def _pick_metric(case: dict):
    """根据用例 category 选择裁判指标。"""
    category = case.get("category", "db")
    return _CATEGORY_METRIC.get(category, factual_correctness)


def _read_generated_file(session_id: str) -> str | None:
    """
    读取会话目录下最新生成的报告文件内容（.md 优先）。

    report 类题目的评测对象是「生成的文件内容」，而非 run_deep_agent 的
    返回摘要（后者只是"报告已生成"之类的完成通知）。
    """
    # 项目根目录下的 output/session_{session_id}
    session_dir = Path(__file__).resolve().parent.parent / "app" / "output" / f"session_{session_id}"
    if not session_dir.exists():
        return None

    md_files = sorted(session_dir.glob("**/*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    if md_files:
        try:
            return md_files[0].read_text(encoding="utf-8")
        except Exception:
            return None
    return None


async def run_one(case: dict) -> dict:
    """真实跑一个用例，返回评测结果。"""
    session_id = f"eval_{case['id']}"
    started = time.time()

    # 真实执行 agent（会触发 DB/网络/RAGFlow 等工具）
    output = await run_deep_agent(case["query"], session_id)
    elapsed = time.time() - started

    # report 类题目：评测对象是生成的文件内容，而非返回摘要
    category = case.get("category", "db")
    if category == "report":
        file_content = _read_generated_file(session_id)
        actual_output = file_content or output or ""
    else:
        actual_output = output or ""

    # 按题型构建 test case 并选指标
    tc = LLMTestCase(
        input=case["query"],
        actual_output=actual_output,
        expected_output=case.get("golden_fact"),
    )
    metric = _pick_metric(case)
    metric.measure(tc)

    return {
        "id": case["id"],
        "query": case["query"],
        "category": category,
        "golden_fact": case.get("golden_fact"),
        "actual_output": actual_output,
        "score": metric.score,
        "passed": metric.success,
        "reason": metric.reason,
        "elapsed_seconds": round(elapsed, 2),
    }


def _all_cases():
    """汇总所有题型用例（DB + 网络 + RAGFlow + 报告）。"""
    db = [{**c, "category": "db"} for c in DB_CASES]
    return db + GENERATIVE_CASES


async def main(case_ids: list[str], category: str | None):
    cases = _all_cases()
    if category:
        cases = [c for c in cases if c.get("category") == category]
    if case_ids:
        cases = [c for c in cases if c["id"] in case_ids]

    if not cases:
        print(f"未找到匹配用例（category={category}, ids={case_ids}）")
        sys.exit(1)

    print(f"开始评测 {len(cases)} 条用例，真实调用 run_deep_agent ...\n")

    results = []
    for case in cases:
        print(f"=== [{case.get('category','db')}] {case['id']}: {case['query']} ===")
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
        print(f"  {mark} [{r['category']}] {r['id']}: score={r['score']}")
    print(f"\n报告已保存: {report_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="真实 agent 评测")
    parser.add_argument("case_ids", nargs="*", help="只跑指定用例 id")
    parser.add_argument("--category", choices=["db", "web", "ragflow", "report"], help="只跑某一类题型")
    args = parser.parse_args()

    asyncio.run(main(args.case_ids, args.category))
