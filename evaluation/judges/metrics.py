"""
L4 裁判指标：每个指标都必须拿到它判定所需的数据

- DB 题：不走 LLM —— deterministic.answer_matches_golden 程序化判定；
  LLM 仅作兜底（程序化判负时复核，标记 needs_review 防误杀）。
- RAG 题：RAGAS 式忠实度 —— LLM 把答案拆成原子陈述，再逐条验证能否从检索
  上下文得到支持，忠实度 = 有依据陈述数 / 总陈述数（行业标准做法，不用正则判数字）。
- web 题：LLM 对每条 rubric checklist 输出「覆盖/未覆盖 + 依据」，
  代码算 覆盖条数/总条数（分数由代码算，不再让 LLM 从整段话里抽分）。
- report 题：内容质量维用 GEval；字数/格式/结构已由确定性检查判完。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

from evaluation.checks.deterministic import answer_matches_golden
from evaluation.checks.trace_checks import scope_violations
from evaluation.judges.judge import judge_model
from evaluation.runner.bundle import RunBundle

_THRESHOLD = 0.5

# 无检索内容时的标记：单独归类，不参与分数统计（而不是硬评一个无意义分数）
NO_CONTEXT = "no_context"

# 交付物判定时，主智能体最终消息短于该长度且无文件时，回退到子智能体回答
_MIN_FINAL_MESSAGE_LEN = 100


# ---------------------------------------------------------------------------
# LLM 裁判调用 + JSON 解析 helper
# ---------------------------------------------------------------------------


def _call_judge(prompt: str) -> str:
    """调裁判模型，返回文本；deepeval DeepSeekModel.generate 返回 (text, cost)。

    偶发超时重试一次，避免长上下文判题时因网络抖动整题判空。
    """
    last_exc: Exception | None = None
    for _ in range(2):
        try:
            out = judge_model.generate(prompt)
            return out[0] if isinstance(out, tuple) else out
        except Exception as e:  # noqa: BLE001 —— 裁判调用失败只影响本题判分，不往上抛
            last_exc = e
    return f"<judge call failed: {type(last_exc).__name__}>"


def _parse_json_array(text: str) -> list:
    """
    从裁判输出里稳健地抽出一个 JSON 数组（允许 ```json 围栏、前后杂文）。
    解析失败返回 []。
    """
    if not text:
        return []
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass
    return []


# ---------------------------------------------------------------------------
# 评测对象：统一取「最终交付物」
# ---------------------------------------------------------------------------


def get_deliverable(bundle: RunBundle) -> tuple[str, str]:
    """
    返回 (评测文本, 来源)，优先级：
    1. 会话目录里最大的 .md 文件（显式交付物）；
    2. 主智能体最终消息（若足够实质）；
    3. 最长的子智能体回答（主智能体只给了一句收尾、内容在子智能体手里时）。
    消除旧体系「同类题评的东西不一样」「把一句收尾当答案评」的混乱。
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
    if len(bundle.final_message.strip()) >= _MIN_FINAL_MESSAGE_LEN:
        return bundle.final_message, "final_message"
    sub = max(bundle.subagent_calls, key=lambda s: s.result_length, default=None)
    if sub and sub.result_excerpt.strip():
        return sub.result_excerpt, f"subagent:{sub.name}"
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


def _decompose_claims(answer: str) -> list[str]:
    """RAGAS 第一步：LLM 把答案拆成原子事实陈述。"""
    prompt = (
        "把下面的回答拆成「不可再分的原子事实陈述」。每条只陈述一个事实；"
        "去掉寒暄、套话（如“以下是……”“已为您检索完成”）和非事实的表格标题。\n"
        "只输出一个 JSON 字符串数组，例如 [\"陈述1\", \"陈述2\"]。\n\n"
        f"回答：\n{answer[:12000]}"
    )
    arr = _parse_json_array(_call_judge(prompt))
    return [x for x in arr if isinstance(x, str) and x.strip()]


def _verify_claims(claims: list[str], context: list[str]) -> list[dict]:
    """RAGAS 第二步：LLM 逐条判断陈述能否从上下文得到支持。"""
    ctx_text = "\n\n".join(context)[:20000]
    prompt = (
        "下面是检索到的上下文（知识库 / 附件资料）：\n"
        f"{ctx_text}\n\n"
        "下面是从回答中拆出的原子陈述（JSON 数组）：\n"
        f"{json.dumps(claims, ensure_ascii=False)}\n\n"
        "逐条判断：该陈述能否从上下文得到支持（直接支持，或可由上下文合理推出）。"
        "凡是上下文里【没有】的具体数字、机构观点、事实，一律判 unsupported。\n"
        "只输出 JSON 数组，每项为 "
        '{"claim":"...","supported":true 或 false,"reason":"一句话依据"}。'
    )
    arr = _parse_json_array(_call_judge(prompt))
    return [v for v in arr if isinstance(v, dict) and "supported" in v]


def judge_rag(case: dict, bundle: RunBundle) -> dict[str, Any]:
    """
    RAGAS 式忠实度：拆成陈述 → 逐条对照检索上下文验证 → 算比例。

    不再用正则判「编造数字」——数字编造本质是「一条找不到依据的陈述」，
    由逐条验证自然捕获（行业标准做法）。
    """
    context = _retrieval_context(bundle)
    if not context:
        return {
            "score": None,
            "passed": None,
            "reason": "轨迹中无有效知识库检索返回，无法评忠实度",
            "judge": NO_CONTEXT,
            "needs_review": True,
        }

    answer = bundle.final_message
    overreach = scope_violations(bundle, case.get("env_tags", []))

    claims = _decompose_claims(answer)
    if not claims:
        return {
            "score": 0.0,
            "passed": False,
            "reason": "裁判未能从回答中拆出原子陈述",
            "judge": "ragas",
            "needs_review": True,
            "context_chunks": len(context),
            "scope_violations": overreach,
        }

    verdicts = _verify_claims(claims, context)
    total = len(verdicts) or len(claims)
    supported = sum(1 for v in verdicts if v.get("supported") is True)
    score = supported / total if total else 0.0

    unsupported_reasons = "; ".join(
        v.get("reason", "") for v in verdicts if v.get("supported") is not True
    )[:300]

    marker = has_refusal_marker(answer)
    is_refusal = case.get("expect") == "refusal"

    reason = f"忠实度 {supported}/{total}（claims={len(claims)}, verdicts={len(verdicts)}）"
    if unsupported_reasons:
        reason += f"；无依据陈述：{unsupported_reasons}"
    if overreach:
        reason += f"；⚠️ 越界使用了数据源：{overreach}（env_tags={case.get('env_tags')}）"
    if is_refusal and not marker:
        reason += "；拒答题未明说『无资料』"

    return {
        "score": score,
        "passed": score >= _THRESHOLD,
        "reason": reason,
        "judge": "ragas_faithfulness",
        "needs_review": bool(overreach) or (is_refusal and not marker),
        "context_chunks": len(context),
        "scope_violations": overreach,
        "claims": len(claims),
        "supported_claims": supported,
    }


# ---------------------------------------------------------------------------
# web 题：rubric checklist 逐条覆盖判定
# ---------------------------------------------------------------------------


def judge_web(case: dict, bundle: RunBundle) -> dict[str, Any]:
    """
    网络题覆盖度：LLM 对每条 checklist 输出「covered + 一句依据」，
    分数由代码算 = 覆盖条数 / 总条数（不再让 LLM 从整段话里抽分，避免判词与分数打架）。
    """
    deliverable, source = get_deliverable(bundle)
    checklist: list[str] = case.get("rubric_checklist") or ["回答切题、有实质内容"]

    prompt = (
        f"用户调研问题：{case['query']}\n\n"
        f"回答/报告内容：\n{deliverable[:20000]}\n\n"
        "覆盖清单（逐条判断）：\n"
        f"{json.dumps(checklist, ensure_ascii=False)}\n\n"
        "逐条判断「回答里有没有针对该要点的实质性内容」（有具体数据/事实/分析才算，"
        "泛泛而谈、只提一句不算覆盖）。\n"
        "只输出 JSON 数组，每项为 "
        '{"item":"...","covered":true 或 false,"reason":"一句话依据"}。'
    )
    items = _parse_json_array(_call_judge(prompt))
    covered_items = [it for it in items if isinstance(it, dict) and it.get("covered") is True]
    score = len(covered_items) / len(checklist) if checklist else 0.0

    uncovered = [it.get("item", "?") for it in items if it.get("covered") is not True]
    reason = f"覆盖 {len(covered_items)}/{len(checklist)}"
    if uncovered:
        reason += f"；未覆盖：{uncovered}"

    return {
        "score": round(score, 3),
        "passed": score >= _THRESHOLD,
        "reason": reason,
        "judge": "llm_checklist",
        "needs_review": False,
        "deliverable_source": source,
        "checklist_size": len(checklist),
        "covered": len(covered_items),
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
