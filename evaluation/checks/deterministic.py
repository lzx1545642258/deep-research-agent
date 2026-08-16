"""
确定性检查：能用代码判定的绝不用 LLM

覆盖：
1. DB 题：golden_sql 在线重算标准值（防数据漂移）+ 答案数字/名称程序化比对
2. 报告题：产物文件存在性 / 扩展名 / 中文字数 / Markdown 结构
3. L2 契约：答案关键数字可回溯到 execute_sql_query 返回（数值可溯源）
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

# ---------------------------------------------------------------------------
# 数字归一化与抽取
# ---------------------------------------------------------------------------

# 匹配：47,000 / 47000 / 4.7万 / 1.2亿 / 4.12万亿 / 1032460.00，允许带单位后缀。
# 末尾可选日期成分（月/日/号/年/季度），命中即视为日期而非事实数字。
_NUM_RE = re.compile(
    r"(-?\d[\d,]*(?:\.\d+)?)\s*(万亿|亿|万)?\s*(月|日|号|年|季度)?"
)

_UNIT_MULT = {"万": 1e4, "亿": 1e8, "万亿": 1e12}


def extract_numbers(text: str) -> list[float]:
    """从文本中抽取数字（中文「万/亿/万亿」单位已换算为绝对值；日期成分剔除）。"""
    out = []
    for m in _NUM_RE.finditer(text):
        raw, unit, date_unit = m.group(1), m.group(2), m.group(3)
        if date_unit:
            continue  # 12月 / 2025年 / 3季度 等日期成分，非事实数字
        try:
            v = float(raw.replace(",", ""))
        except ValueError:
            continue
        if v == int(v) and 1900 <= int(v) <= 2099:
            continue  # 裸年份（如「2025-2026」「2025Q4」中的 2025），非事实数字
        if unit:
            v *= _UNIT_MULT[unit]
        out.append(v)
    return out


def answer_numbers(answer: str, query: str = "") -> list[float]:
    """
    抽取答案中的「关键数字」：日期成分已剔除；再剔除问题文本中已出现的数字
    （如「100 盒」这类题目自带数字不属于答案产出的事实）。
    """
    query_nums = set(extract_numbers(query)) if query else set()
    return [v for v in extract_numbers(answer) if v not in query_nums]


# ---------------------------------------------------------------------------
# DB 题：golden_sql 重算 + 程序化比对
# ---------------------------------------------------------------------------


def run_golden_sql(sql: str) -> Any:
    """
    在评测库在线执行 golden_sql，返回首行首列标量。

    每次评测实时重算，而不是信任数据集里硬编码的 golden_fact——
    数据库内容漂移时 golden 自动跟随，不会静默过期。
    """
    from mysql.connector import connect

    from app.tools.db_tools import get_db_config

    with connect(**get_db_config()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    if not rows or not rows[0]:
        raise ValueError(f"golden_sql 无结果：{sql}")
    return rows[0][0]


def answer_matches_golden(
    answer: str, golden: Any, query: str = "", rel_tol: float = 1e-4
) -> tuple[bool, str]:
    """
    程序化比对答案与 golden：
    - golden 可转数字 → 在答案关键数字中找精确匹配（容差相对 1e-4，吸收 4.7万≈47000 这类换算）
    - 否则按名称子串匹配（如药品名「连花清瘟胶囊」）
    返回 (是否匹配, 判定说明)。
    """
    try:
        target = float(golden)
    except (TypeError, ValueError):
        target = None

    if target is None:
        ok = str(golden) in answer
        return ok, f"名称匹配：golden={golden!r} {'在' if ok else '不在'}答案中"

    candidates = answer_numbers(answer, query)
    for v in candidates:
        if abs(v - target) <= max(abs(target) * rel_tol, 1e-9):
            return True, f"数字匹配：答案含 {v:g} ≈ golden {target:g}"
    return False, f"数字不匹配：golden={target:g}，答案关键数字={candidates[:10]}"


# 只有 |值| >= 该阈值的数字才作为「可判编造」的事实数字：
# 更小的整数（文档数/知识库数/序号/月份等）是 agent 自身的元信息，噪声太大，交给语义裁判。
_FABRICATION_MIN_MAGNITUDE = 10.0


def _matches_context(v: float, ctx_magnitudes: list[float]) -> bool:
    """|v| 是否能在上下文的数值（按绝对值）中找到近似匹配（吸收负号与舍入误差）。"""
    a = abs(v)
    return any(abs(a - c) <= max(0.5, 0.01 * c) for c in ctx_magnitudes)


# 量值后缀：数字后紧跟这些才视为「量值」（排除 4680电池/21700电池 这类产品型号名）
_QUANTITY_SUFFIXES = (
    "%", "％", "点", "元", "美元", "盒", "个", "家", "种", "倍", "次", "项",
    "人", "条", "份", "件", "台", "张", "笔", "套", "瓶", "粒", "片", "袋",
    "支", "吨", "米",
)


def _fabrication_candidates(text: str, query: str = "") -> list[float]:
    """
    抽取「可判编造」的数字：只认量值（带 万/亿/万亿 单位，或紧跟量词/百分比/币种），
    排除「4680 电池」这类产品型号名，并剔除题目里已出现的数字。
    """
    query_nums = set(extract_numbers(query)) if query else set()
    out = []
    for m in _NUM_RE.finditer(text):
        raw, unit, date_unit = m.group(1), m.group(2), m.group(3)
        if date_unit:
            continue
        v = float(raw.replace(",", ""))
        if unit:
            v *= _UNIT_MULT[unit]
        if v in query_nums:
            continue
        after = text[m.end():].lstrip()
        is_quantity = bool(unit) or any(
            after.startswith(s) for s in _QUANTITY_SUFFIXES
        )
        if is_quantity:
            out.append(v)
    return out


def numeric_fabrication(
    answer: str, context_list: list[str], query: str = ""
) -> tuple[bool, list[float]]:
    """
    数字编造的确定性检查：答案中的关键数字若不来自【实际用到的所有来源】，即为编造。

    注意语义：context_list 应传入 agent 这次【真正使用过的全部信息源】的工具返回
    （知识库 + 附件 + 网络 + 数据库……）。这样：
    - 数字在任何来源里都找不到 → 真编造（凭空捏造）；
    - 数字来自超范围来源（如知识库题里混入网络数据）→ 不是编造，是「越界」，
      由 trace_checks.scope_violations 单独判定，不能在这里一票否决。

    校准实验已证明：LLM 裁判对「编造的具体数字」不可靠（deepseek-v4-pro 也判 1.0），
    因此数字编造必须用代码判。规则：
    - 只考察「量值」（带单位/量词/百分比），排除 4680电池 这类型号名；
    - 仅考察 |值| >= 10 的事实数字（小整数是元信息噪声）；
    - 按绝对值 + 1% 容差近似匹配（吸收「下降15.9%」vs「-15.9%」的符号差与浮点舍入）；
    - 日期成分（年/月/日/季度）已在抽取阶段剔除。
    返回 (是否无编造, 被判定为编造的数字列表)。
    """
    ctx_magnitudes = []
    for c in context_list:
        ctx_magnitudes.extend(abs(v) for v in extract_numbers(c))

    fabricated = [
        v
        for v in _fabrication_candidates(answer, query)
        if abs(v) >= _FABRICATION_MIN_MAGNITUDE
        and not _matches_context(v, ctx_magnitudes)
    ]
    return (not fabricated, fabricated)


def fmt_number(v: float) -> str:
    """把浮点数值按中文习惯回显为原文风格（200000000.0 -> '2亿'，5000000.0 -> '500万'）。"""
    v = float(v)
    if v == int(v):
        i = int(v)
        for unit, mult in (("亿", 1e8), ("万", 1e4)):
            if i % int(mult) == 0:
                return f"{int(i // mult)}{unit}"
        return str(i)
    return f"{v:g}"


def fmt_numbers(values: list[float]) -> str:
    return "、".join(fmt_number(v) for v in values)


# ---------------------------------------------------------------------------
# L2 契约：答案数字可回溯到 SQL 返回（数值可溯源）
# ---------------------------------------------------------------------------


def numeric_traceability(
    answer: str,
    sql_result_excerpts: list[str],
    query: str = "",
) -> tuple[float, list[float]]:
    """
    答案中的关键数字有多大比例能在 execute_sql_query 的返回内容里找到。

    归一化方式：两边都走 extract_numbers 抽成数值集合再比对，
    避免千分位/单位写法差异造成误判。
    返回 (覆盖率 0~1, 未回溯到的数字列表)。

    注意：这是【软信号】而非硬门槛——agent 拉原始行自行求和时，
    聚合值（如 SUM=47000）不会字面出现在返回里（原始行是 20000/27000）。
    因此它只进报告做质量信号，不做 pass/fail 断言。
    """
    keys = answer_numbers(answer, query)
    if not keys:
        return 1.0, []
    sql_nums: set[float] = set()
    for excerpt in sql_result_excerpts:
        sql_nums.update(extract_numbers(excerpt))
    missing = [v for v in keys if v not in sql_nums]
    return (len(keys) - len(missing)) / len(keys), missing


# ---------------------------------------------------------------------------
# 报告题：产物确定性检查
# ---------------------------------------------------------------------------


def count_cjk_chars(text: str) -> int:
    """中文字数口径：CJK 字符 + 连续字母/数字词各算 1 字。"""
    cjk = len(re.findall(r"[一-鿿]", text))
    words = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk + words


def markdown_structure(text: str) -> dict[str, Any]:
    """Markdown 结构信号：标题层级数、是否有引言/结论类章节。"""
    headings = re.findall(r"^(#{1,6})\s+(.+)$", text, flags=re.M)
    titles = [t.strip() for _lvl, t in headings]
    joined = " ".join(titles)
    return {
        "heading_count": len(headings),
        "max_depth": max((len(lvl) for lvl, _t in headings), default=0),
        "has_intro": bool(re.search(r"引言|概述|摘要|背景", joined)),
        "has_conclusion": bool(re.search(r"结论|总结|建议|展望", joined)),
    }


def check_report_artifacts(
    session_dir: str,
    expected_format: Optional[str] = None,  # "md" / "pdf" / None=任意
    min_words: int = 0,
) -> dict[str, Any]:
    """
    报告产物硬检查（全部确定性，无 LLM）：
    文件存在、扩展名符合题目要求、中文字数达标、Markdown 结构完整。
    """
    d = Path(session_dir)
    files = list(d.rglob("*")) if d.exists() else []
    files = [f for f in files if f.is_file()]
    result: dict[str, Any] = {
        "files": [f.name for f in files],
        "file_exists": bool(files),
        "format_ok": None,
        "word_count": None,
        "min_words_ok": None,
        "structure": None,
        "passed": False,
    }
    if not files:
        return result

    if expected_format:
        result["format_ok"] = any(f.suffix.lower() == f".{expected_format}" for f in files)

    md_files = [f for f in files if f.suffix.lower() == ".md"]
    if md_files:
        text = max(md_files, key=lambda f: f.stat().st_size).read_text(
            encoding="utf-8", errors="ignore"
        )
        result["word_count"] = count_cjk_chars(text)
        result["min_words_ok"] = (
            result["word_count"] >= min_words if min_words else None
        )
        result["structure"] = markdown_structure(text)

    checks = [result["file_exists"]]
    if result["format_ok"] is not None:
        checks.append(result["format_ok"])
    if result["min_words_ok"] is not None:
        checks.append(result["min_words_ok"])
    result["passed"] = all(checks)
    return result
