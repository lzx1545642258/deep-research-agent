"""
轨迹解析模块：把 monitor 收集的事件轨迹转成结构化的工具/助手调用序列。

供 L2（工具调用正确性）和 L3（编排/路由）使用。

事件轨迹里 event 类型约定（与 monitor.py 一致）：
- assistant_call: 主智能体调用某个子智能体，data 含 description
- tool_start: 某个工具被调用，message 形如 "开始执行工具: <工具名>"，data 含 args
- session_created / task_result / task_cancelled / error: 其它生命周期事件
"""

from typing import Any, List


def extract_tool_calls(trace: List[dict[str, Any]]) -> List[str]:
    """
    从轨迹中提取「工具名称」序列（按发生顺序）。

    tool_start 事件的 message 形如 "开始执行工具: 数据库表数据查询工具：execute_sql_query"，
    这里取冒号/中文冒号后的最后一段作为归一化工具名。
    """
    names: List[str] = []
    for ev in trace:
        if not isinstance(ev, dict) or ev.get("event") != "tool_start":
            continue
        msg = ev.get("message", "")
        # 归一化：取最后一个冒号后的片段，并去除首尾空格
        if ":" in msg or "：" in msg:
            msg = msg.replace("：", ":").split(":")[-1].strip()
        names.append(msg)
    return names


def extract_assistant_calls(trace: List[dict[str, Any]]) -> List[str]:
    """
    从轨迹中提取「被调用的子智能体名称」序列（按发生顺序）。

    assistant_call 事件的 data 里含 assistant_name（见 monitor.report_assistant），
    若缺省则回退到 message 文本（"正在调用助手: xxx"）。
    """
    names: List[str] = []
    for ev in trace:
        if not isinstance(ev, dict) or ev.get("event") != "assistant_call":
            continue
        data = ev.get("data") or {}
        name = data.get("assistant_name")
        if not name:
            name = ev.get("message", "")
            # message 形如 "正在调用助手: xxx"，取冒号后部分
            if ":" in name or "：" in name:
                name = name.replace("：", ":").split(":")[-1].strip()
        if isinstance(name, str):
            names.append(name.strip())
    return names


def has_event(trace: List[dict[str, Any]], event_type: str) -> bool:
    """轨迹中是否出现了某个事件类型。"""
    return any(
        isinstance(ev, dict) and ev.get("event") == event_type for ev in trace
    )


def summarize_trace(trace: List[dict[str, Any]]) -> dict:
    """
    汇总轨迹的结构化摘要，便于评测断言与报告输出。
    """
    return {
        "tool_calls": extract_tool_calls(trace),
        "assistant_calls": extract_assistant_calls(trace),
        "had_task_result": has_event(trace, "task_result"),
        "had_error": has_event(trace, "error"),
        "event_count": len(trace),
    }
