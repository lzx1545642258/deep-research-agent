"""
DeepEval 评测用例：数据库确定性用例演示

演示两个核心能力：
1. FaithfulnessMetric —— 判断答案是否忠于检索到的上下文（抓幻觉）
2. GEval —— 用自定义标准判分（事实正确性，锚定 golden_fact）

运行方式（在项目根目录）：
    uv run pytest evaluation/test_db_eval.py -v -s
    或
    deepeval test run evaluation/test_db_eval.py
"""

import pytest

from deepeval import assert_test
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.metrics import FaithfulnessMetric, GEval

from evaluation.judge import judge_model


# 离线演示用样例：手写 actual_output，用于验证「裁判能力」本身（不跑真实 agent）。
# 真实评测请用 run_agent_eval.py（真跑 run_deep_agent 拿输出）。
_DEMO_CASES = [
    {
        "id": "demo-correct",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": "布洛芬缓释胶囊在 inventory 表共 3 个批次：2000 + 15000 + 30000 = 47000 盒。",
        "actual_output": "布洛芬缓释胶囊的总库存量是 47000 盒。",
        "golden_fact": "47000",
    },
    {
        "id": "demo-hallucination",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": "布洛芬缓释胶囊在 inventory 表共 3 个批次：2000 + 15000 + 30000 = 47000 盒。",
        "actual_output": "布洛芬缓释胶囊的总库存量是 99999 盒，且近期销售增长很快。",
        "golden_fact": "47000",
    },
]


# GEval：事实正确性（锚定 golden_fact，判断答案数字是否与正确答案一致）
factual_correctness = GEval(
    name="Factual Correctness",
    criteria=(
        "判断「实际输出」中的关键事实/数字是否与「期望输出」一致。"
        "期望输出即标准答案。若实际输出中的数字与期望输出不符，"
        "或编造了期望输出之外的关键数字，则判定为事实错误。"
    ),
    evaluation_steps=[
        "提取「实际输出」中出现的所有关键数字和事实表述",
        "将这些数字与「期望输出」（标准答案）对比",
        "若任一关键数字与期望输出不符，判为事实错误（低分）",
        "若关键数字完全一致，判为正确（高分）",
        "输出 0 到 1 之间的分数",
    ],
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT,
    ],
    model=judge_model,
    threshold=0.5,
)


def _make_case(item: dict) -> LLMTestCase:
    """把演示样例转成 DeepEval 的 LLMTestCase。"""
    return LLMTestCase(
        input=item["query"],
        actual_output=item["actual_output"],
        # 用 expected_output 承载标准答案，GEval 判分时据此对比
        expected_output=item["golden_fact"],
        retrieval_context=[item["context"]],
    )


@pytest.mark.parametrize(
    "item",
    [c for c in _DEMO_CASES if c["id"] == "demo-hallucination"],
    ids=lambda c: c["id"],
)
def test_faithfulness_catches_hallucination(item):
    """
    演示：FaithfulnessMetric 能识别「编造数字」并给出非满分。

    注意：FaithfulnessMetric 的分数粒度较粗（0 / 0.5 / 1 档），
    对于「单个数字错误」这类事实性偏差，它通常落在 0.5 这一中间档
    （reason 会明确指出矛盾），而不会像 GEval 那样给到 0.0。
    因此精确到数字的幻觉检测请用 test_geval_catches_hallucination。
    """
    metric = FaithfulnessMetric(model=judge_model, threshold=0.5, include_reason=True)
    metric.measure(_make_case(item))
    # 断言：幻觉答案不应得满分（score <= 0.5 即被识别出忠实度问题）
    assert metric.score <= 0.5, (
        f"评判器未能识别幻觉，score={metric.score}, reason={metric.reason}"
    )


# 正向用例：回答正确的条目，事实正确性应达到阈值
_CORRECT_CASES = [c for c in _DEMO_CASES if c["id"] != "demo-hallucination"]


@pytest.mark.parametrize(
    "item",
    _CORRECT_CASES,
    ids=lambda c: c["id"],
)
def test_factual_correctness(item):
    """正向用例：正确回答应通过事实正确性判分（分数 >= 阈值）。"""
    assert_test(_make_case(item), [factual_correctness])


@pytest.mark.parametrize(
    "item",
    [c for c in _DEMO_CASES if c["id"] == "demo-hallucination"],
    ids=lambda c: c["id"],
)
def test_geval_catches_hallucination(item):
    """演示：GEval 事实正确性能识别幻觉答案（分数应低于阈值）。"""
    factual_correctness.measure(_make_case(item))
    assert factual_correctness.score < 0.5, (
        f"GEval 未能识别幻觉，score={factual_correctness.score}, reason={factual_correctness.reason}"
    )
