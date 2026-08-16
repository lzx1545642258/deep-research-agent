"""
评测裁判模型（LLM-as-judge）配置

与旧 evaluation/judge.py 的差别：
- 默认模型升级为 deepseek-v4-pro（强于被评模型 deepseek-v4-flash，降低自评偏差）；
- 裁判启用前必须通过 judges/calibrate.py 校准（人机一致率 ≥ 90%）。

从 .env 读取 JUDGE_BASE_URL / JUDGE_API_KEY / JUDGE_MODEL。
"""

import os

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

# RAGAS 式忠实度需要裁判一次性读入较长的上下文（拆陈述 + 逐条验证），
# 默认 88.5s/attempt、180s/task 容易超时，这里放宽超时预算。
os.environ.setdefault("DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE", "300")
os.environ.setdefault("DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE", "600")

from deepeval.models import DeepSeekModel  # noqa: E402


def get_judge_model() -> DeepSeekModel:
    """
    根据 JUDGE_* 环境变量构建 DeepEval 裁判模型。

    :raises ValueError: 缺少必要裁判配置时抛出，便于评测脚本快速定位
    """
    base_url = os.getenv("JUDGE_BASE_URL")
    api_key = os.getenv("JUDGE_API_KEY")
    model = os.getenv("JUDGE_MODEL", "deepseek-v4-pro")

    missing = []
    if not api_key:
        missing.append("JUDGE_API_KEY")
    if not model:
        missing.append("JUDGE_MODEL")
    if missing:
        raise ValueError(
            f"缺少裁判模型配置：{', '.join(missing)}，请在 .env 中补齐 JUDGE_* 字段"
        )

    # DeepSeekModel 内部把 base_url 硬编码为官方地址，且 kwargs 里传 base_url
    # 会与其硬编码值冲突（dict 重复键报错）。因此先构造再手动覆盖 base_url 属性。
    m = DeepSeekModel(model=model, api_key=api_key)
    if base_url:
        m.base_url = base_url
    return m


# 模块级单例：评测用例 import 一次即可复用同一个裁判模型
judge_model = get_judge_model()
