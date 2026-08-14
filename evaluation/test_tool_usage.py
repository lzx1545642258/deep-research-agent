"""
L2 工具调用正确性评测（多数据源）

对每条用例真实调用 run_deep_agent(collect_trace=True)，断言：
1. 路由正确：调用了预期的子智能体
2. 工具命中：轨迹中出现了预期的工具（normalize 后匹配）

覆盖三类数据源：
- 数据库（db_cases.py）：list_sql_tables / execute_sql_query
- 网络（tool_usage_cases.py）：internet_search
- RAGFlow（tool_usage_cases.py）：get_assistant_list / create_ask_delete

运行方式（项目根目录）：
    .venv/bin/python -m pytest evaluation/test_tool_usage.py -v
"""

import asyncio

import pytest

from app.agent.main_agent import run_deep_agent
from evaluation.datasets.db_cases import DB_CASES
from evaluation.datasets.tool_usage_cases import TOOL_USAGE_CASES
from evaluation.trace_parser import extract_assistant_calls, extract_tool_calls


def _normalize_tool(name: str) -> str:
    """工具名归一化：取冒号后最后一段函数名，转小写。"""
    return name.split(":")[-1].strip().lower()


def _normalize_assistant(name: str) -> str:
    """助手名归一化：去掉「正在调用助手: 」前缀，纯中文名。"""
    name = name.replace("：", ":").split(":")[-1].strip()
    return name


async def _run_once(case: dict):
    """真跑一个用例，返回 (output, trace)。"""
    output, trace = await run_deep_agent(
        case["query"], f"eval_l2_{case['id']}", collect_trace=True
    )
    return output, trace


def _assert_usage(case: dict, output: str, trace: list):
    """通用断言：路由命中 + 工具命中 + 答案非空。"""
    assistants = [_normalize_assistant(a) for a in extract_assistant_calls(trace)]
    expected_subagent = case["expected_subagent"]
    assert expected_subagent in assistants, (
        f"[{case['id']}] 未路由到「{expected_subagent}」，实际调用: {assistants}"
    )

    tools = [_normalize_tool(t) for t in extract_tool_calls(trace)]
    for expected_tool in case["expected_tools"]:
        assert expected_tool in tools, (
            f"[{case['id']}] 未调用工具 {expected_tool}，实际工具: {tools}"
        )

    assert output and output.strip(), f"[{case['id']}] agent 返回了空结果"


# ---------- 数据库用例（db_cases.py 里的可跑用例）----------
_DB_CASES = [
    c
    for c in DB_CASES
    if c["id"] != "db-002-buprofen-stock-hallucination"
]
# 给 DB 用例补上工具链元数据（db_cases 原本没有 expected 字段）
_DB_CASES_WITH_META = [
    {
        **c,
        "expected_subagent": "数据库查询助手",
        "expected_tools": ["list_sql_tables", "execute_sql_query"],
    }
    for c in _DB_CASES
]

# 合并所有用例
_ALL_CASES = _DB_CASES_WITH_META + TOOL_USAGE_CASES


@pytest.mark.parametrize(
    "case",
    _ALL_CASES,
    ids=lambda c: c["id"],
)
def test_tool_usage(case):
    """L2：多数据源用例应路由到预期子智能体并命中预期工具。"""
    output, trace = asyncio.run(_run_once(case))
    _assert_usage(case, output, trace)
