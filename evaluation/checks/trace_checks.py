"""
轨迹断言（L2/L3）：纯函数，输入 RunBundle，输出 (是否通过, 说明)

与旧体系的差别：
- 旧 L2 断言「工具名在展示字符串里出现过」——SQL 写错也过、走 get_table_data
  捷径答对却挂；新断言是「有效调用」：status=success 且返回非空。
- 旧 L3 混合题只断言单一子智能体出现；新断言是集合包含：期望的必须全部命中。
"""

from __future__ import annotations

from evaluation.runner.bundle import RunBundle, ToolCallRecord

# deepagents 内置工具（规划/文件系统/子智能体调度），不属于业务能力断言对象
INTERNAL_TOOLS = {
    "task",
    "write_todos",
    "read_file",
    "write_file",
    "edit_file",
    "ls",
    "glob",
    "grep",
    "execute",
}


def business_tool_calls(
    bundle: RunBundle, scope: str | None = None
) -> list[ToolCallRecord]:
    """业务工具调用记录（过滤 deepagents 内置工具）；scope 如 'sub:数据库查询助手'。"""
    return [
        t
        for t in bundle.tool_calls
        if t.name not in INTERNAL_TOOLS and (scope is None or t.agent_scope == scope)
    ]


def called_business_tools(bundle: RunBundle) -> list[str]:
    return [t.name for t in business_tool_calls(bundle)]


def called_subagents(bundle: RunBundle) -> list[str]:
    return [s.name for s in bundle.subagent_calls]


# ---------------------------------------------------------------------------
# L3：路由断言（集合包含）
# ---------------------------------------------------------------------------


def check_routing(bundle: RunBundle, expected_subagents: list[str]) -> tuple[bool, str]:
    """期望子智能体必须【全部】出现在轨迹中（混合题不再只查一个）。"""
    actual = set(called_subagents(bundle))
    missing = [s for s in expected_subagents if s not in actual]
    if missing:
        return False, f"缺少路由：{missing}，实际调用：{sorted(actual)}"
    return True, f"路由全命中：{expected_subagents}"


# ---------------------------------------------------------------------------
# L2：有效调用断言（status=success 且返回非空）
# ---------------------------------------------------------------------------


def check_effective_tool(
    bundle: RunBundle, tool_name: str, subagent: str | None = None
) -> tuple[bool, str]:
    """
    至少一次「有效」的工具调用：被调过 + 执行成功 + 返回非空。
    subagent 可选：限定必须发生在某个子智能体作用域内（如 '数据库查询助手'）。
    """
    scope = f"sub:{subagent}" if subagent else None
    records = [t for t in business_tool_calls(bundle, scope) if t.name == tool_name]
    if not records:
        return False, (
            f"未有效调用 {tool_name}"
            + (f"（{subagent} 作用域）" if subagent else "")
            + f"，实际业务工具：{called_business_tools(bundle)}"
        )
    effective = [t for t in records if t.status == "success" and t.result_excerpt.strip()]
    if not effective:
        statuses = [(t.status, t.result_excerpt[:60]) for t in records]
        return False, f"{tool_name} 调用了 {len(records)} 次但全部无效：{statuses}"
    return True, f"{tool_name} 有效调用 {len(effective)}/{len(records)} 次"


def check_sql_results(bundle: RunBundle) -> list[str]:
    """返回全部 execute_sql_query 的返回摘要，供数值可回溯检查使用。"""
    return [
        t.result_excerpt
        for t in business_tool_calls(bundle)
        if t.name == "execute_sql_query" and t.status == "success"
    ]


def check_no_infra_error(bundle: RunBundle) -> tuple[bool, str]:
    if bundle.error:
        return False, bundle.error
    return True, ""
