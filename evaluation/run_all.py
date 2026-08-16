"""
统一评测入口：一键运行四层评测。

    L1   工具单元测试（确定性，零 LLM）
    L2   工具调用正确性（有效调用契约，真跑 agent + bundle 轨迹）
    L3   编排/路由质量（集合路由契约，真跑 agent + bundle 轨迹）
    L4   端到端质量（真跑 agent + 程序化/LLM 裁判，n 次采样）

L2/L3/L4 在 run_eval 中【一次真跑、多层复用】（同源判定），
pytest 薄壳（test_tool_usage/test_orchestration）供单层 dev/CI。

运行方式（项目根目录）：
    .venv/bin/python -m evaluation.run_all            # 全量（含真实 agent）
    .venv/bin/python -m evaluation.run_all --layer l1
    .venv/bin/python -m evaluation.run_all --layer l2
    .venv/bin/python -m evaluation.run_all --layer l3
    .venv/bin/python -m evaluation.run_all --layer l4
"""

import argparse
import subprocess
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

LAYERS = {
    "l1": {
        "desc": "L1 工具单元测试（确定性，零 LLM）",
        "cmd": lambda: [sys.executable, "-m", "pytest", "-q", "evaluation/test_tools.py"],
    },
    "l2": {
        "desc": "L2 工具调用正确性（真跑 agent + 轨迹断言）",
        "cmd": lambda: [sys.executable, "-m", "pytest", "-q", "evaluation/test_tool_usage.py"],
    },
    "l3": {
        "desc": "L3 编排/路由质量（真跑 agent + 轨迹断言）",
        "cmd": lambda: [sys.executable, "-m", "pytest", "-q", "evaluation/test_orchestration.py"],
    },
    "l4": {
        "desc": "L4 端到端质量（真跑 agent + 裁判，n 次采样）",
        "cmd": lambda: [sys.executable, "-m", "evaluation.run_eval"],
    },
}


def run_layer(name: str) -> int:
    layer = LAYERS[name]
    print(f"\n{'=' * 60}")
    print(f"▶ {layer['desc']}")
    print(f"{'=' * 60}\n")
    result = subprocess.run(layer["cmd"](), cwd=EVAL_DIR.parent)
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="一键运行深研多智能体评测")
    parser.add_argument(
        "--layer",
        choices=list(LAYERS.keys()),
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
