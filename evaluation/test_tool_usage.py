"""
L2 工具调用正确性（薄壳）：真跑一条用例 → 复用 runner 的 bundle → 轨迹契约断言

- 断言「有效调用」（status=success 且返回非空），而非旧版的「工具名出现过」；
- 环境门控：依赖服务不可用则 skip（不再硬挂）；
- 与 L3/L4 同源：全量评测请用 run_eval（一次真跑多层复用），本文件供单层 dev/CI。

运行：.venv/bin/python -m pytest evaluation/test_tool_usage.py -v
"""

import asyncio
from datetime import datetime

import pytest

from evaluation.checks.health import skip_if_unavailable
from evaluation.checks.trace_checks import check_effective_tool
from evaluation.datasets import ALL_CASES
from evaluation.runner import run_case


async def _run_once(case: dict):
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    return await run_case(case, run_id=f"l2_{run_id}")


@pytest.mark.parametrize("case", ALL_CASES, ids=lambda c: c["id"])
def test_effective_tool_usage(case):
    """L2：期望工具必须发生至少一次【有效】调用。"""
    skip_if_unavailable(case.get("env_tags", []))
    bundle = asyncio.run(_run_once(case))

    assert bundle.error is None, f"[{case['id']}] infra 错误：{bundle.error}"
    for tool in case.get("expected_tools", []):
        ok, msg = check_effective_tool(bundle, tool)
        assert ok, f"[{case['id']}] {msg}"
