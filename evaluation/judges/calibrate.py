"""
裁判校准：用人工标注样例验证裁判模型可靠性

判定管线启用/更换裁判模型后必须先跑本校准：
    .venv/bin/python -m evaluation.judges.calibrate

- 逐条运行 datasets/judge_calibration.py 中的人工标注样例；
- 人机一致率 >= 0.9 退出码 0，否则退出码 1（此时不得采信该裁判的 L4 分数）；
- 只消耗裁判模型 token，不跑真实 agent，秒级-分钟级完成，可进 CI。
"""

from __future__ import annotations

import sys

from evaluation.datasets.judge_calibration import CALIBRATION_CASES
from evaluation.judges.metrics import (
    judge_db,
    judge_rag,
    judge_report_content,
    judge_web,
)
from evaluation.runner.bundle import RunBundle, ToolCallRecord

_AGREEMENT_GATE = 0.9


def _fake_bundle(sample: dict) -> RunBundle:
    """把校准样例包装成判定函数需要的 RunBundle（不跑真实 agent）。"""
    tool_calls = []
    if sample.get("context"):
        tool_calls = [
            ToolCallRecord(
                name="create_ask_delete",
                status="success",
                result_excerpt=c,
                result_length=len(c),
                agent_scope="sub:RAGFlow助手",
            )
            for c in sample["context"]
        ]
    return RunBundle(
        case_id=sample["id"],
        run_id="calibration",
        query=sample["query"],
        final_message=sample["answer"],
        tool_calls=tool_calls,
        session_dir="<calibration>",
    )


def _judge(sample: dict) -> dict:
    dim = sample["dim"]
    case = {
        "id": sample["id"],
        "query": sample["query"],
        "golden_fact": sample.get("golden"),
        "rubric_checklist": sample.get("rubric_checklist"),
        # rag 样例的 env_tags 标记为 ragflow，避免 scope_violations 误报 create_ask_delete 越界
        "env_tags": ["ragflow"] if dim == "rag" else [],
    }
    bundle = _fake_bundle(sample)
    if dim == "db":
        return judge_db(case, bundle)
    if dim == "rag":
        return judge_rag(case, bundle)
    if dim == "web":
        return judge_web(case, bundle)
    if dim == "report":
        return judge_report_content(case, bundle)
    raise ValueError(f"未知校准维度：{dim}")


def main() -> int:
    results = []
    for sample in CALIBRATION_CASES:
        r = _judge(sample)
        actual = bool(r["passed"])
        agree = actual == sample["expected"]
        results.append(agree)
        mark = "✅" if agree else "❌"
        print(
            f"{mark} [{sample['dim']}] {sample['id']}: "
            f"期望={'通过' if sample['expected'] else '失败'}，"
            f"实际={'通过' if actual else '失败'}，score={r['score']}"
        )
        if not agree:
            print(f"    reason: {r['reason']}")

    agreement = sum(results) / len(results)
    print(f"\n人机一致率：{agreement:.0%}（{sum(results)}/{len(results)}），门槛 {_AGREEMENT_GATE:.0%}")
    if agreement < _AGREEMENT_GATE:
        print("❌ 裁判校准未通过：该裁判模型的 L4 分数不可采信")
        return 1
    print("✅ 裁判校准通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
