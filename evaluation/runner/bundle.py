"""
RunBundle：一次评测运行的完整证据包

每条用例真跑一次，把「最终回答 + 结构化轨迹（工具名/参数/返回）+ 子智能体调用
+ 产物清单 + 环境指纹」整体落盘到 evaluation/runs/{run_id}/{case_id}.json。
L2/L3/L4 各层判定全部从 bundle 离线读取，保证：
1. 一次真跑、多层复用（同题不再被各层重复执行，结果可归因到同一次 run）；
2. session_id 携带 run_id，产物目录每次全新，杜绝跨 run 陈旧文件假阳性。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


@dataclass
class ToolCallRecord:
    """一次工具调用：名字 + 参数 + 返回摘要 + 状态 + 作用域。"""

    name: str
    args: dict[str, Any] = field(default_factory=dict)
    result_excerpt: str = ""
    result_length: int = 0
    status: str = "unknown"  # success / error / unknown（只有调用没见返回时）
    agent_scope: str = "main"  # main / sub:<子智能体名>


@dataclass
class SubagentCallRecord:
    """一次子智能体调用（主智能体 task 工具）：路由 + 子智能体最终回答摘要。"""

    name: str
    description: str = ""
    result_excerpt: str = ""
    result_length: int = 0
    status: str = "unknown"


@dataclass
class RunBundle:
    case_id: str
    run_id: str
    query: str
    final_message: str = ""
    error: Optional[str] = None  # infra 类错误（超时/异常/空输出），与质量失败区分
    elapsed_seconds: float = 0.0
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    subagent_calls: list[SubagentCallRecord] = field(default_factory=list)
    artifacts: list[dict[str, Any]] = field(default_factory=list)  # {filename, size}
    session_dir: str = ""
    env: dict[str, Any] = field(default_factory=dict)

    # -- 序列化 ----------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "RunBundle":
        d = dict(d)
        d["tool_calls"] = [ToolCallRecord(**t) for t in d.get("tool_calls", [])]
        d["subagent_calls"] = [
            SubagentCallRecord(**s) for s in d.get("subagent_calls", [])
        ]
        return cls(**d)


def save_bundle(bundle: RunBundle, runs_dir: Path = RUNS_DIR) -> Path:
    path = runs_dir / bundle.run_id / f"{bundle.case_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(bundle.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def load_bundle(case_id: str, run_id: str, runs_dir: Path = RUNS_DIR) -> RunBundle:
    path = runs_dir / run_id / f"{case_id}.json"
    return RunBundle.from_dict(json.loads(path.read_text(encoding="utf-8")))


def latest_run_id(runs_dir: Path = RUNS_DIR) -> Optional[str]:
    """返回最近一次 run 的 id（目录名即 run_id，按名称倒序取最新）。"""
    if not runs_dir.exists():
        return None
    runs = sorted(p.name for p in runs_dir.iterdir() if p.is_dir())
    return runs[-1] if runs else None
