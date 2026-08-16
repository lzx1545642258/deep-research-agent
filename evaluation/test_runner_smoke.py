"""
runner 冒烟测试（约定锁）：真跑一条最小 web 用例，验证事件流采集管线完好

作用：main_agent.py 的运行时约定（目录规则 / ContextVar / path 指令模板）或
deepagents/langgraph 升级导致事件流结构变化时，本测试立刻红，杜绝采集层静默失效。

需要 tavily 可用（零 MySQL/RAGFlow 依赖），约 1-2 分钟、消耗少量业务 token。
运行：.venv/bin/python -m pytest evaluation/test_runner_smoke.py -v -s
"""

import pytest

from evaluation.checks import trace_checks
from evaluation.checks.health import skip_if_unavailable
from evaluation.runner import load_bundle, run_case

_CASE = {
    "id": "smoke-web",
    "query": "搜索 2025 年中国医药行业市场规模，用一句话总结即可，不要生成文件。",
    "env_tags": ["tavily"],
}


@pytest.mark.asyncio
async def test_runner_collects_structured_trace():
    skip_if_unavailable(_CASE["env_tags"])

    bundle = await run_case(_CASE, run_id="smoke", timeout=300)

    # 1. 无 infra 错误、有最终回答
    assert bundle.error is None, f"runner 报错：{bundle.error}"
    assert bundle.final_message.strip(), "未捕获主智能体最终回答"

    # 2. 路由与工具调用被结构化捕获（这正是旧 monitor 字符串解析做不到验证的）
    assert trace_checks.called_subagents(bundle), "未捕获任何子智能体调用"
    assert "internet_search" in trace_checks.called_business_tools(bundle), (
        f"未捕获 internet_search 调用，实际：{trace_checks.called_business_tools(bundle)}"
    )

    # 3. 工具返回内容被捕获（RAG 忠实度/数值回溯的数据源）
    search = [
        t for t in bundle.tool_calls if t.name == "internet_search" and t.status == "success"
    ]
    assert search and search[0].result_excerpt.strip(), "internet_search 返回内容未捕获"

    # 3b. 命名空间归因：子图里的工具调用必须挂到子智能体名下，不得是 <unknown>
    assert all(t.agent_scope == "sub:网络搜索助手" for t in search), (
        f"作用域归因失败：{[(t.name, t.agent_scope) for t in search]}"
    )

    # 4. 子智能体回答被捕获（task ToolMessage）
    assert bundle.subagent_calls[0].result_excerpt.strip(), "子智能体回答未捕获"

    # 5. bundle 落盘/读取往返一致
    loaded = load_bundle(bundle.case_id, bundle.run_id)
    assert loaded.final_message == bundle.final_message
    assert [t.name for t in loaded.tool_calls] == [t.name for t in bundle.tool_calls]
