"""
评测裁判模型（LLM-as-judge）配置模块

从 .env 读取独立的 JUDGE_* 字段，初始化 DeepEval 的裁判模型。
与业务 LLM 配置（OPENAI_* / LLM_MODEL）完全解耦，便于后续单独升级/切换裁判模型。
"""

import os
from dotenv import find_dotenv, load_dotenv

from deepeval.models import DeepSeekModel

# 加载项目根目录 .env（与后端 llm.py 的加载方式保持一致）
load_dotenv(find_dotenv())


def get_judge_model() -> DeepSeekModel:
    """
    根据 JUDGE_* 环境变量构建 DeepEval 裁判模型。

    :return: 配置好的 DeepSeekModel 实例，作为 DeepEval 各指标的裁判模型
    :raises ValueError: 缺少必要裁判配置时抛出，便于评测脚本快速定位
    """
    base_url = os.getenv("JUDGE_BASE_URL")
    api_key = os.getenv("JUDGE_API_KEY")
    model = os.getenv("JUDGE_MODEL", "deepseek-v4-flash")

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

    # 若配置了自定义 JUDGE_BASE_URL（如内网代理/其它兼容端点），覆盖默认官方地址
    if base_url:
        m.base_url = base_url

    return m


# 模块级单例：评测用例 import 一次即可复用同一个裁判模型
judge_model = get_judge_model()
