"""
L3 编排/路由质量（薄壳）：真跑一条用例 → 复用 runner 的 bundle → 集合路由断言

- expected_subagents 是【集合】，混合题必须全部命中才算过（旧版只查一个）；
- 环境门控：依赖服务不可用则 skip。

运行：.venv/bin/python -m pytest evaluation/test_orchestration.py -v
"""

import asyncio
from datetime import datetime

import pytest

from evaluation.checks.health import skip_if_unavailable
from evaluation.checks.trace_checks import check_routing
from evaluation.datasets import ALL_CASES
from evaluation.runner import run_case


async def _run_once(case: dict):
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    return await run_case(case, run_id=f"l3_{run_id}")


@pytest.mark.parametrize("case", ALL_CASES, ids=lambda c: c["id"])
def test_subagent_routing(case):
    """L3：主智能体必须路由到【所有】预期子智能体。"""
    skip_if_unavailable(case.get("env_tags", []))
    bundle = asyncio.run(_run_once(case))

    assert bundle.error is None, f"[{case['id']}] infra 错误：{bundle.error}"
    ok, msg = check_routing(bundle, case.get("expected_subagents", []))
    assert ok, f"[{case['id']}] {msg}"
