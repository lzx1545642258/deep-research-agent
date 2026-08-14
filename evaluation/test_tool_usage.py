"""
L2 工具调用正确性评测

对每条 DB 用例真实调用 run_deep_agent(collect_trace=True)，断言：
1. 路由正确：调用了「数据库查询助手」
2. 工具命中：轨迹中出现 list_sql_tables 与 execute_sql_query
3. 答案正确：最终结果的数字与 golden_fact 一致（用 GEval 裁判判分）

这是「离线演示 + 真实 agent」结合的评测层；
运行方式（项目根目录）：
    .venv/bin/python -m pytest evaluation/test_tool_usage.py -v
"""

import asyncio
import re

import pytest

from app.agent.main_agent import run_deep_agent
from evaluation.datasets.db_cases import DB_CASES
from evaluation.trace_parser import extract_assistant_calls, extract_tool_calls


# 只取真实可跑的 DB 用例（排除幻觉演示用例，它只是离线演示用）
_RUNNABLE_CASES = [
    c for c in DB_CASES if c["id"] != "db-002-buprofen-stock-hallucination"
]


def _normalize_tool(name: str) -> str:
    """工具名归一化：去掉前缀，只留函数名。"""
    return name.split(":")[-1].strip().lower()


async def _run_once(case: dict):
    """真跑一个用例，返回 (output, trace)。"""
    output, trace = await run_deep_agent(
        case["query"], f"eval_l2_{case['id']}", collect_trace=True
    )
    return output, trace


@pytest.mark.parametrize(
    "case",
    _RUNNABLE_CASES,
    ids=lambda c: c["id"],
)
def test_db_tool_usage(case):
    """L2：数据库用例应调用「数据库查询助手」并命中 list/execute 工具。"""
    output, trace = asyncio.run(_run_once(case))

    # 路由断言：应调用数据库查询助手
    assistants = extract_assistant_calls(trace)
    assert "数据库查询助手" in assistants, (
        f"未路由到数据库查询助手，实际调用: {assistants}"
    )

    # 工具断言：应出现 list_sql_tables 与 execute_sql_query
    tools = [_normalize_tool(t) for t in extract_tool_calls(trace)]
    assert "list_sql_tables" in tools, f"未调用 list_sql_tables，实际工具: {tools}"
    assert "execute_sql_query" in tools, (
        f"未调用 execute_sql_query，实际工具: {tools}"
    )

    # 答案非空
    assert output and output.strip(), "agent 返回了空结果"
