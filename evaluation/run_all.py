"""
统一评测入口：一键运行四层评测。

    L1   工具单元测试（确定性，零 LLM）
    L2   工具调用正确性（真跑 agent + 轨迹断言）
    L3   编排/路由质量（真跑 agent + 轨迹断言）
    L4   端到端质量（真跑 agent + LLM 裁判打分）

运行方式（项目根目录）：
    .venv/bin/python -m evaluation.run_all            # 全量（含真实 agent，约 15-20 分钟）
    .venv/bin/python -m evaluation.run_all --l1       # 只跑 L1（快，零成本）
    .venv/bin/python -m evaluation.run_all --l2       # 只跑 L2
    .venv/bin/python -m evaluation.run_all --l3       # 只跑 L3
    .venv/bin/python -m evaluation.run_all --l4       # 只跑 L4

说明：
- L1 不依赖 LLM 与外部服务，最快、可进 CI；
- L2/L3/L4 会真实调用 run_deep_agent（消耗 LLM token 与 DB/网络工具），适合定期跑。
"""

import argparse
import subprocess
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

LAYERS = {
    "l1": {
        "desc": "L1 工具单元测试（确定性，零 LLM）",
        "files": ["evaluation/test_tools.py"],
    },
    "l2": {
        "desc": "L2 工具调用正确性（真跑 agent + 轨迹断言）",
        "files": ["evaluation/test_tool_usage.py"],
    },
    "l3": {
        "desc": "L3 编排/路由质量（真跑 agent + 轨迹断言）",
        "files": ["evaluation/test_orchestration.py"],
    },
    "l4": {
        "desc": "L4 端到端质量（真跑 agent + LLM 裁判打分）",
        "files": ["evaluation/run_agent_eval.py"],
    },
}


def run_layer(name: str) -> int:
    layer = LAYERS[name]
    print(f"\n{'=' * 60}")
    print(f"▶ {layer['desc']}")
    print(f"{'=' * 60}\n")

    if name == "l4":
        # L4 是独立脚本（真实命题 + 裁判打分），不是 pytest 单测
        cmd = [sys.executable, "-m", "evaluation.run_agent_eval"]
    else:
        cmd = [sys.executable, "-m", "pytest", "-v"] + layer["files"]

    result = subprocess.run(cmd, cwd=EVAL_DIR.parent)
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="一键运行深研多智能体评测")
    parser.add_argument(
        "--layer",
        choices=list(LAYERS.keys()),
        dest="layer",
        default=None,
        help="只跑指定层（默认跑全部四层）",
    )
    args = parser.parse_args()

    layers_to_run = [args.layer] if args.layer else list(LAYERS.keys())

    failed = []
    for name in layers_to_run:
        code = run_layer(name)
        if code != 0:
            failed.append(name)
            print(f"\n❌ {LAYERS[name]['desc']} 失败（exit {code}）\n")
        else:
            print(f"\n✅ {LAYERS[name]['desc']} 通过\n")

    print(f"\n{'=' * 60}")
    if failed:
        print(f"评测完成：{len(failed)} 层失败 → {', '.join(failed)}")
        return 1
    print(f"评测完成：全部 {len(layers_to_run)} 层通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
