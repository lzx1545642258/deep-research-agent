"""
L3 编排/路由质量评测

对每条路由用例真实调用 run_deep_agent(collect_trace=True)，断言：
- 主智能体是否把任务路由到了「预期子智能体」
- （可选）执行顺序是否合规（先取信息，再生成文件）

这是纯轨迹断言（确定性，不用 LLM 判分）。
运行方式（项目根目录）：
    .venv/bin/python -m pytest evaluation/test_orchestration.py -v
"""

import asyncio

import pytest

from app.agent.main_agent import run_deep_agent
from evaluation.datasets.orchestration_cases import ORCHESTRATION_CASES
from evaluation.trace_parser import extract_assistant_calls


async def _run_once(case: dict):
    output, trace = await run_deep_agent(
        case["query"], f"eval_l3_{case['id']}", collect_trace=True
    )
    return output, trace


@pytest.mark.parametrize(
    "case",
    ORCHESTRATION_CASES,
    ids=lambda c: c["id"],
)
def test_subagent_routing(case):
    """L3：主智能体应把任务路由到预期子智能体。"""
    output, trace = asyncio.run(_run_once(case))

    assistants = extract_assistant_calls(trace)
    expected = case["expected_subagent"]

    assert expected in assistants, (
        f"[{case['id']}] 未路由到预期子智能体「{expected}」"
        f"（query={case['query']}），实际调用: {assistants}"
    )
