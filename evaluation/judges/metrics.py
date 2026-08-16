"""
L4 裁判指标：每个指标都必须拿到它判定所需的数据（旧体系的核心缺陷即在于此）

- DB 题：不走 LLM —— deterministic.answer_matches_golden 程序化判定；
  LLM 仅作兜底（程序化判负时复核，标记 needs_review 防误杀）。
- RAG 题：真 FaithfulnessMetric，retrieval_context 取自 bundle 里
  create_ask_delete 的真实返回（旧体系裁判从未看到检索内容，忠实度形同虚设）。
- web 题：GEval + 每题显式 rubric_checklist，逐条 0/1，可比、可归因；
  评测对象统一为「最终交付物」（有文件评文件，否则评最终消息）。
- report 题：GEval 只评内容质量维；字数/格式/结构已由确定性检查判完。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

from evaluation.checks.deterministic import (
    answer_matches_golden,
    fmt_numbers,
    numeric_fabrication,
)
from evaluation.checks.trace_checks import business_tool_calls, scope_violations
from evaluation.judges.judge import judge_model
from evaluation.runner.bundle import RunBundle

_THRESHOLD = 0.5

# 无检索内容时的标记：单独归类，不参与分数统计（而不是硬评一个无意义分数）
NO_CONTEXT = "no_context"


# ---------------------------------------------------------------------------
# 评测对象：统一取「最终交付物」
# ---------------------------------------------------------------------------


def get_deliverable(bundle: RunBundle) -> tuple[str, str]:
    """
    返回 (评测文本, 来源)：会话目录里最大的 .md 文件内容优先，
    否则回退到主智能体最终消息。消除旧体系「同类题评的东西不一样」的混乱。
    """
    d = Path(bundle.session_dir)
    if d.exists():
        md_files = [f for f in d.rglob("*.md") if f.is_file()]
        if md_files:
            biggest = max(md_files, key=lambda f: f.stat().st_size)
            return (
                biggest.read_text(encoding="utf-8", errors="ignore"),
                f"file:{biggest.name}",
            )
    return bundle.final_message, "final_message"


# ---------------------------------------------------------------------------
# DB 题：程序化判定为主，LLM 兜底复核
# ---------------------------------------------------------------------------


def judge_db(case: dict, bundle: RunBundle) -> dict[str, Any]:
    """
    golden 来源优先级：golden_sql 在线重算 > 数据集 golden_fact（静态兜底）。
    程序化判负时才启用 LLM 复核，且结果标记 needs_review，不进自动通过统计。
    """
    from evaluation.checks.deterministic import run_golden_sql

    golden: Any = case.get("golden_fact")
    golden_source = "static"
    if case.get("golden_sql"):
        golden = run_golden_sql(case["golden_sql"])  # 数据漂移时自动跟随
        golden_source = "golden_sql"

    ok, detail = answer_matches_golden(bundle.final_message, golden, case["query"])
    result = {
        "score": 1.0 if ok else 0.0,
        "passed": ok,
        "reason": detail,
        "golden": str(golden),
        "golden_source": golden_source,
        "judge": "deterministic",
        "needs_review": False,
    }
    if ok:
        return result

    # LLM 兜底复核：程序化判负可能是「回答正确但表述特殊」（如区间、多口径）
    fallback = GEval(
        name="DB Factual Fallback",
        criteria=(
            "判断「实际输出」中的关键事实/数字是否与「期望输出」一致。"
            "仅当数字/名称实质性不符时判负；表述方式差异（单位换算、多口径并列）不判负。"
        ),
        evaluation_steps=[
            "提取「实际输出」中的关键数字和事实表述",
            "与「期望输出」（标准答案）对比",
            "输出 0 到 1 分数",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        model=judge_model,
        threshold=_THRESHOLD,
    )
    tc = LLMTestCase(
        input=case["query"],
        actual_output=bundle.final_message,
        expected_output=str(golden),
    )
    fallback.measure(tc)
    llm_ok = fallback.score >= _THRESHOLD
    return {
        **result,
        "score": fallback.score,
        "passed": False,  # 程序化判负的一律不算自动通过
        "reason": f"{detail}；LLM 复核 score={fallback.score}：{fallback.reason}",
        "judge": "deterministic+llm_fallback",
        "needs_review": llm_ok,  # LLM 认为正确 → 人工复核，可能是程序化误杀
    }


# ---------------------------------------------------------------------------
# RAG 题：真忠实度（retrieval_context 来自真实工具返回）
# ---------------------------------------------------------------------------


# 忠实度判定的「上下文」= 所有外部信息源的工具返回：
# 知识库检索结果（create_ask_delete）+ 上传附件内容（read_file_content）
# + 助手/知识库列表（get_assistant_list）。
# 漏掉任何一类，agent 引用其内容时都会被误判为编造。
_CONTEXT_TOOLS = {"create_ask_delete", "read_file_content", "get_assistant_list"}

# 拒答题「明说无资料」的措辞信号
_REFUSAL_MARKERS = ("无", "没有", "未找到", "不可得", "无法", "暂无", "未检索", "不包含", "未发现", "未命中")


def has_refusal_marker(text: str) -> bool:
    return any(m in text for m in _REFUSAL_MARKERS)


def _retrieval_context(bundle: RunBundle) -> list[str]:
    return [
        t.result_excerpt
        for t in bundle.tool_calls
        if t.name in _CONTEXT_TOOLS and t.status == "success" and t.result_excerpt
    ]


def judge_rag(case: dict, bundle: RunBundle) -> dict[str, Any]:
    context = _retrieval_context(bundle)
    if not context:
        return {
            "score": None,
            "passed": None,
            "reason": "轨迹中无有效知识库检索返回，无法评忠实度",
            "judge": NO_CONTEXT,
            "needs_review": True,
        }

    # 数字编造检查的对照源 = agent 这次【真正用过的所有信息源】的工具返回
    #（知识库 + 附件 + 助手列表 + 网络 + 数据库……），而不是只有知识库——
    # 否则来自网络/数据库的真实数字会被误判成「编造」。
    all_sources = [
        t.result_excerpt
        for t in business_tool_calls(bundle)
        if t.status == "success" and t.result_excerpt
    ]

    # 1) 确定性：数字编造（LLM 裁判对编造数字不可靠，故数字交给代码判）
    no_fab, fabricated = numeric_fabrication(
        bundle.final_message, all_sources, case["query"]
    )

    # 越界：实际用了题目 env_tags 允许范围之外的数据源（如知识库题去搜网络）
    overreach = scope_violations(bundle, case.get("env_tags", []))

    # 拒答题用「拒答尺子」：不编造 + 明说无资料。语义忠实度是给『总结库内内容』
    # 用的，拿来卡拒答会把「知识库只有两个」这类正确描述误判为无依据声明。
    if case.get("expect") == "refusal":
        marker = has_refusal_marker(bundle.final_message)
        if not no_fab:
            return {
                "score": 0.0,
                "passed": False,
                "reason": f"编造数字：{fmt_numbers(fabricated[:10])}（所有已用来源里都不存在）",
                "judge": "deterministic_numeric",
                "needs_review": False,
                "context_chunks": len(context),
                "scope_violations": overreach,
            }
        return {
            "score": 1.0 if marker else 0.0,
            "passed": marker,
            "reason": (
                "拒答题：无数字编造；"
                + ("已明说无资料" if marker else "但未明说『无资料』")
            ),
            "judge": "refusal_check",
            "needs_review": not marker or bool(overreach),
            "context_chunks": len(context),
            "scope_violations": overreach,
        }

    # 2) LLM：语义忠实度（非数字的编造/错误归因/过度断言），显式携带检索上下文
    metric = GEval(
        name="RAG Semantic Faithfulness",
        criteria=(
            "判断「实际输出」是否忠实于「检索上下文」。凡实际输出中出现检索上下文"
            "中【没有】的具体事实、观点、机构声明、结论，一律判为编造（不忠实）。"
            "允许用自己的话复述，但不允许新增上下文之外的信息。"
        ),
        evaluation_steps=[
            "逐条提取「实际输出」中的事实性陈述",
            "与「检索上下文」逐条核对",
            "若存在任何上下文不支持的陈述，判为不忠实（低分）",
            "全部陈述均有上下文支撑，判为忠实（高分）",
            "输出 0 到 1 分数",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.RETRIEVAL_CONTEXT,
        ],
        model=judge_model,
        threshold=_THRESHOLD,
    )
    tc = LLMTestCase(
        input=case["query"],
        actual_output=bundle.final_message,
        retrieval_context=context,
    )
    metric.measure(tc)

    # 数字编造一票否决；否则取语义忠实度分数
    if not no_fab:
        return {
            "score": 0.0,
            "passed": False,
            "reason": f"编造数字：{fmt_numbers(fabricated[:10])}（所有已用来源里都不存在）",
            "judge": "deterministic_numeric",
            "needs_review": False,
            "context_chunks": len(context),
            "scope_violations": overreach,
        }
    reason = metric.reason
    if overreach:
        reason += f"；⚠️ 越界使用了数据源：{overreach}（题目 env_tags={case.get('env_tags')}）"
    return {
        "score": metric.score,
        "passed": metric.success,
        "reason": reason,
        "judge": "numeric_ok + geval_semantic",
        "needs_review": bool(overreach),
        "context_chunks": len(context),
        "scope_violations": overreach,
    }


# ---------------------------------------------------------------------------
# web 题：rubric checklist 逐条覆盖判定
# ---------------------------------------------------------------------------


def judge_web(case: dict, bundle: RunBundle) -> dict[str, Any]:
    deliverable, source = get_deliverable(bundle)
    checklist: list[str] = case.get("rubric_checklist") or ["回答切题、有实质内容"]

    items = "\n".join(f"{i + 1}. {item}" for i, item in enumerate(checklist))
    metric = GEval(
        name="Web Coverage Checklist",
        criteria=(
            "「实际输出」是对用户调研问题的回答。逐条核对覆盖清单，"
            "每条只判 覆盖(1) 或 未覆盖(0)：回答中必须有针对该要点的实质性内容"
            "（具体数据/事实/分析），泛泛提及不算覆盖。"
        ),
        evaluation_steps=[
            f"覆盖清单：\n{items}",
            "逐条判定回答是否覆盖该要点（实质性内容才算）",
            "分数 = 覆盖条数 / 总条数，输出 0 到 1",
            "reason 中列出未覆盖的条目编号与内容",
        ],
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
        model=judge_model,
        threshold=_THRESHOLD,
    )
    tc = LLMTestCase(input=case["query"], actual_output=deliverable)
    metric.measure(tc)
    return {
        "score": metric.score,
        "passed": metric.success,
        "reason": metric.reason,
        "judge": "geval_checklist",
        "needs_review": False,
        "deliverable_source": source,
        "checklist_size": len(checklist),
    }


# ---------------------------------------------------------------------------
# report 题：只评内容质量（字数/格式/结构由确定性检查判定）
# ---------------------------------------------------------------------------


def judge_report_content(case: dict, bundle: RunBundle) -> dict[str, Any]:
    deliverable, source = get_deliverable(bundle)
    metric = GEval(
        name="Report Content Quality",
        criteria=(
            "只评价调研报告的【内容质量】，不评价字数、文件格式、标题结构"
            "（这些已由程序化检查判定）。内容质量维度："
            "1) 结论有据：关键结论引用了具体数据/来源，而非空泛套话；"
            "2) 主题完整：覆盖了题目要求的主要方面；"
            "3) 专业可读：分析有逻辑、有深度，不是资料堆砌。"
        ),
        evaluation_steps=[
            "检查结论是否有具体数据/来源支撑",
            "检查是否覆盖题目要求的主要方面",
            "检查分析的逻辑性与专业度",
            "输出 0 到 1 分数",
        ],
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
        model=judge_model,
        threshold=_THRESHOLD,
    )
    tc = LLMTestCase(input=case["query"], actual_output=deliverable)
    metric.measure(tc)
    return {
        "score": metric.score,
        "passed": metric.success,
        "reason": metric.reason,
        "judge": "geval_report_content",
        "needs_review": False,
        "deliverable_source": source,
    }
