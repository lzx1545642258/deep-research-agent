"""
eval 侧 agent runner：从 LangGraph 事件流采集结构化轨迹（不依赖 monitor 展示字符串）

与 app.agent.main_agent.run_deep_agent 的关系：
- 复用同一个 main_agent 图与同一套会话环境约定（session 目录 / ContextVar / path 指令），
  但自己消费 astream(subgraphs=True) 事件流，直接拿到「工具名 + 参数 + 返回内容」，
  无需在 app 代码里做任何评测埋点；
- 若 main_agent.py 的运行时约定变更（目录规则、ContextVar、path 指令模板），
  本文件的 _prepare_session / _PATH_INSTRUCTION 需同步修改——
  evaluation/test_runner_smoke.py 的冒烟测试会锁定这一约定，漂移即红。

事件流结构（Phase 0 spike 已验证，deepagents 0.5.7 + langgraph 1.1.10）：
- 根作用域 ns==()：主智能体 model 节点的 AIMessage 带 tool_calls；
  name=="task" 即子智能体调用（args: subagent_type/description）。
- 子图作用域 ns==("tools:<pregel_task_id>",)：子智能体内部事件。
  注意：命名空间 id 是 Pregel 任务 id，【不等于】task 工具调用的 tool_call_id，
  归因靠 finalize() 的内容匹配（子智能体最终回答 == 根作用域 task ToolMessage 内容）。
- ToolMessage 统一带 tool_call_id / name / status / content，
  根作用域的 task ToolMessage 即子智能体最终回答。
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Optional

from app.agent.main_agent import main_agent, project_root_path
from app.api.context import (
    reset_session_context,
    set_session_context,
    set_thread_context,
)

from evaluation.runner.bundle import (
    RunBundle,
    SubagentCallRecord,
    ToolCallRecord,
    save_bundle,
)

# 工具返回内容的安全上限（500KB，仅防病态超大文件）。
# 数字忠实度/数值回溯判定需要【完整】检索内容做锚点，截断会导致真实数字被误判为编造
#（rag-004 的 82% 即因此被误伤），故此处只留病态上限、不做语义级截断。
_RESULT_EXCERPT_LIMIT = 500_000

# 评测附件夹具目录：evaluation/fixtures/{case_id}/ 下的文件会在 run 前复制进会话目录，
# 模拟生产环境 updated/session_* 的上传文件
_FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

# 与生产 run_deep_agent 保持一致的 path 指令模板（漂移即冒烟测试红）
_PATH_INSTRUCTION = """
    【工作环境指令】
    工作目录: {relative_session_dir}
    {updated_info_prompt}

    规则：
    1. 新生成文件必须保存到工作目录：'{relative_session_dir}/filename'
    2. 读取已上传的文件时，请直接将文件名（例如：'开篇.txt'）作为 filename 参数传入（read_file_content）读取工具，不要带上任何目录前缀。
    3. 使用相对路径，禁止使用绝对路径
    4. 若存在上传文件，请先分析内容
    """

_TIMEOUT_SECONDS = 600  # 跨知识库/多跳题需要更长合成时间（rag-004 曾 300s 超时）


def _prepare_session(session_id: str, case_id: str) -> tuple[str, str]:
    """建会话目录、复制附件夹具，返回 (绝对目录, 相对目录) 与生产约定一致。"""
    session_dir = project_root_path / "output" / f"session_{session_id}"
    # 防御性清理：session_id 含 run_id 理论上全新，若意外撞名则清掉旧产物
    if session_dir.exists():
        shutil.rmtree(session_dir)
    session_dir.mkdir(parents=True, exist_ok=True)

    fixture_dir = _FIXTURES_DIR / case_id
    if fixture_dir.is_dir():
        for f in fixture_dir.iterdir():
            if f.is_file():
                shutil.copy2(f, session_dir / f.name)

    session_dir_str = str(session_dir).replace("\\", "/")
    relative = str(session_dir.relative_to(project_root_path)).replace("\\", "/")
    return session_dir_str, relative


def _env_fingerprint() -> dict[str, Any]:
    """环境指纹：模型版本 + prompt 内容 hash + git 版本，报告可追溯。"""
    def _file_hash(p: Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.exists() else ""

    root = project_root_path.parent  # app/ 的上一级即项目根
    prompt_hash = hashlib.sha256(
        (_file_hash(root / "app" / "prompt" / "prompts.yml")
         + _file_hash(root / "app" / "agent" / "prompts.py")).encode()
    ).hexdigest()[:12]
    try:
        git_hash = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except Exception:
        git_hash = ""
    return {
        "agent_model": os.getenv("LLM_MODEL"),
        "judge_model": os.getenv("JUDGE_MODEL"),
        "prompt_hash": prompt_hash,
        "git_hash": git_hash,
    }


class _TraceCollector:
    """消费 astream(subgraphs=True) 事件流，拼出结构化轨迹。"""

    def __init__(self) -> None:
        self._tools_by_id: dict[str, ToolCallRecord] = {}
        self._subs_by_id: dict[str, SubagentCallRecord] = {}
        self._tool_ns: dict[str, str] = {}  # tool_call_id -> 命名空间 id（"" = 主作用域）
        self._ns_final_text: dict[str, str] = {}  # 命名空间 id -> 该子图最后一条文本消息
        self._ns_first_seen: list[str] = []  # 命名空间首次出现顺序（内容匹配失败时的兜底）
        self.final_message: str = ""

    @staticmethod
    def _ns_id(ns: tuple) -> str:
        return "" if not ns else ns[0].split(":", 1)[-1]

    # -- 事件处理 ----------------------------------------------------------
    def on_ai_message(self, ns: tuple, msg: Any) -> None:
        ns_id = self._ns_id(ns)
        if ns_id and ns_id not in self._ns_first_seen:
            self._ns_first_seen.append(ns_id)
        for tc in getattr(msg, "tool_calls", None) or []:
            if not ns and tc["name"] == "task":
                self._subs_by_id[tc["id"]] = SubagentCallRecord(
                    name=tc["args"].get("subagent_type", "<unknown>"),
                    description=tc["args"].get("description", ""),
                )
            else:
                self._tools_by_id[tc["id"]] = ToolCallRecord(
                    name=tc["name"], args=dict(tc["args"]), agent_scope="main"
                )
                self._tool_ns[tc["id"]] = ns_id
        if msg.content and not getattr(msg, "tool_calls", None):
            if not ns:
                # 根作用域无工具调用的文本消息 = 主智能体候选最终回答，取最后一条
                self.final_message = str(msg.content)
            else:
                # 子智能体候选最终回答（用于命名空间归因的内容匹配）
                self._ns_final_text[ns_id] = str(msg.content)

    def on_tool_message(self, ns: tuple, msg: Any) -> None:
        content = str(msg.content or "")
        excerpt = content[:_RESULT_EXCERPT_LIMIT]
        status = getattr(msg, "status", None) or "unknown"

        if not ns and msg.name == "task":
            rec = self._subs_by_id.get(msg.tool_call_id)
            if rec is not None:
                rec.result_excerpt = excerpt
                rec.result_length = len(content)
                rec.status = status
            return

        rec = self._tools_by_id.get(msg.tool_call_id)
        if rec is None:  # 没见过对应 AIMessage 的兜底（理论上不发生）
            rec = ToolCallRecord(name=msg.name)
            self._tools_by_id[msg.tool_call_id] = rec
            self._tool_ns[msg.tool_call_id] = self._ns_id(ns)
        rec.result_excerpt = excerpt
        rec.result_length = len(content)
        rec.status = status

    # -- 归因与汇总 ----------------------------------------------------------
    def finalize(self) -> None:
        """
        子图命名空间 → 子智能体名的归因。

        命名空间 id 是 Pregel 任务 id，不等于 task 工具调用的 tool_call_id，
        因此用内容匹配：子智能体在子图里的最终文本 == 根作用域 task ToolMessage 内容。
        兜底：按命名空间首次出现顺序对齐子智能体调用顺序。
        """
        ns_scope: dict[str, str] = {}
        unmatched_ns = list(self._ns_first_seen)
        for sub in self._subs_by_id.values():
            head = sub.result_excerpt[:100]
            if not head:
                continue
            for ns_id in list(unmatched_ns):
                final_text = self._ns_final_text.get(ns_id, "")
                if final_text[:100] and (final_text.startswith(head) or head.startswith(final_text[:100])):
                    ns_scope[ns_id] = f"sub:{sub.name}"
                    unmatched_ns.remove(ns_id)
                    break
        # 兜底：顺序对齐
        remaining_subs = [
            s.name for s in self._subs_by_id.values()
            if f"sub:{s.name}" not in ns_scope.values()
        ]
        for ns_id, name in zip(unmatched_ns, remaining_subs):
            ns_scope[ns_id] = f"sub:{name}"

        # 用 tool_call_id → ns_id 映射重写作用域
        for call_id, rec in self._tools_by_id.items():
            ns_id = self._tool_ns.get(call_id, "")
            rec.agent_scope = ns_scope.get(ns_id, "main" if not ns_id else "sub:<unknown>")

    def tool_calls(self) -> list[ToolCallRecord]:
        return list(self._tools_by_id.values())

    def subagent_calls(self) -> list[SubagentCallRecord]:
        return list(self._subs_by_id.values())


async def run_case(
    case: dict,
    run_id: str,
    timeout: int = _TIMEOUT_SECONDS,
    save: bool = True,
) -> RunBundle:
    """
    真跑一条用例并返回 RunBundle（默认落盘）。

    :param case: 用例字典，至少含 id / query；可选附件夹具 evaluation/fixtures/{id}/
    :param run_id: 本轮评测 id（如 20260815_223000），session_id 与产物目录按它隔离
    :param timeout: 单题超时秒数；超时记 infra error，不算质量失败
    """
    case_id = case["id"]
    session_id = f"eval_{run_id}_{case_id}"
    started = time.time()

    # 附件夹具缺失防护：题目声明需要读附件（expected_tools 含 read_file_content）
    # 但 fixtures/{case_id}/ 不存在或无文件时，直接报 infra 错误而非静默让 agent 空跑。
    fixture_dir = _FIXTURES_DIR / case_id
    if "read_file_content" in case.get("expected_tools", []) and not (
        fixture_dir.is_dir() and any(f.is_file() for f in fixture_dir.iterdir())
    ):
        return RunBundle(
            case_id=case_id,
            run_id=run_id,
            query=case["query"],
            error=f"infra: 附件夹具缺失：{fixture_dir}（题目要求 read_file_content 但无夹具文件）",
            env=_env_fingerprint(),
        )

    session_dir_str, relative = _prepare_session(session_id, case_id)
    tok_dir = set_session_context(session_dir_str)
    tok_tid = set_thread_context(session_id)
    config = {"configurable": {"thread_id": session_id}}

    # 与生产一致：有附件时在用户消息里提示先读附件
    fixture_dir = _FIXTURES_DIR / case_id
    updated_info_prompt = ""
    if fixture_dir.is_dir():
        files = [f.name for f in fixture_dir.iterdir() if f.is_file()]
        if files:
            updated_info_prompt = (
                "\n    [已上传文件] 已加载到工作目录:\n"
                + "\n".join(f"    - {f}" for f in files)
                + "\n    请优先使用工具（read_file_content）读取并参考这些文件。"
            )

    query = case["query"] + _PATH_INSTRUCTION.format(
        relative_session_dir=relative, updated_info_prompt=updated_info_prompt
    )

    collector = _TraceCollector()
    error: Optional[str] = None

    async def _consume() -> None:
        async for chunk in main_agent.astream(
            {"messages": [{"role": "user", "content": query}]},
            config=config,
            subgraphs=True,
        ):
            ns, payload = chunk
            if not isinstance(payload, dict):
                continue
            for _node, state in payload.items():
                if not isinstance(state, dict) or not state.get("messages"):
                    continue
                msg = state["messages"][-1]
                msg_type = type(msg).__name__
                if msg_type == "AIMessage":
                    collector.on_ai_message(ns, msg)
                elif msg_type == "ToolMessage":
                    collector.on_tool_message(ns, msg)

    try:
        await asyncio.wait_for(_consume(), timeout=timeout)
    except asyncio.TimeoutError:
        error = f"infra: timeout after {timeout}s"
    except asyncio.CancelledError:
        raise
    except Exception as e:  # agent 异常不吞：归类 infra，与质量失败区分
        error = f"infra: {type(e).__name__}: {e}"
    finally:
        reset_session_context(tok_dir, tok_tid)

    if not error and not collector.final_message.strip():
        error = "infra: empty final message"

    collector.finalize()  # 命名空间归因：子图工具调用挂到对应子智能体名下

    session_dir = Path(session_dir_str)
    artifacts = [
        {"filename": f.name, "size": f.stat().st_size}
        for f in sorted(session_dir.rglob("*"))
        if f.is_file()
    ] if session_dir.exists() else []

    bundle = RunBundle(
        case_id=case_id,
        run_id=run_id,
        query=case["query"],
        final_message=collector.final_message,
        error=error,
        elapsed_seconds=round(time.time() - started, 2),
        tool_calls=collector.tool_calls(),
        subagent_calls=collector.subagent_calls(),
        artifacts=artifacts,
        session_dir=session_dir_str,
        env=_env_fingerprint(),
    )
    if save:
        save_bundle(bundle)
    return bundle
