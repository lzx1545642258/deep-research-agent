# 评测体系（DeepEval）

基于 [DeepEval](https://deepeval.com/) 的 LLM-as-judge 评测体系，用于量化深研多智能体的
事实正确性、忠实度（抓幻觉）等关键质量维度。

## 目录结构

```
evaluation/
├── judge.py              # 裁判模型配置：读取 .env 的 JUDGE_* 字段
├── datasets/
│   └── db_cases.py       # 数据库确定性用例（golden 答案可离线精确算出）
└── test_db_eval.py       # DeepEval 评测用例
```

## 裁判模型配置

裁判模型独立于业务 LLM 配置，通过 `.env` 中的 `JUDGE_*` 字段读取：

| 字段 | 说明 |
|------|------|
| `JUDGE_BASE_URL` | 裁判模型 API 地址（如 `https://api.deepseek.com`） |
| `JUDGE_API_KEY`  | 裁判模型密钥 |
| `JUDGE_MODEL`    | 裁判模型名（如 `deepseek-v4-flash`） |

> 与业务模型（`OPENAI_*` / `LLM_MODEL`）解耦，后续可单独升级裁判模型而不影响线上。

## 运行

先安装依赖：

```bash
uv pip install deepeval pytest
```

再运行评测（在项目根目录）：

```bash
# 方式一：标准 pytest（离线演示，用「手写答案」验证裁判能力，快、无成本）
.venv/bin/python -m pytest evaluation/test_db_eval.py -v

# 方式二：DeepEval 内置 runner
.venv/bin/python -m deepeval test run evaluation/test_db_eval.py

# 方式三：真实 agent 评测（端到端闭环，真跑 run_deep_agent，有 token/工具成本）
.venv/bin/python -m evaluation.run_agent_eval                 # 跑全部 DB 用例
.venv/bin/python -m evaluation.run_agent_eval db-001-buprofen-stock  # 只跑一条
```

> 真实评测会实际调用 LLM 与 MySQL 等工具，需确保 `.env` 里的业务模型配置正确、
> MySQL 已启动；结果落盘到 `evaluation/reports/`（已 gitignore）。

## L1 工具单测（确定性，零 LLM）

```bash
.venv/bin/python -m pytest evaluation/test_tools.py -v
```

覆盖：路径穿越防护（`resolve_path`）、SQL 只读白名单（`execute_sql_query`）。

## 指标说明

| 指标 | 用途 | 适用场景 |
|------|------|---------|
| `FaithfulnessMetric` | 判断答案是否忠于检索上下文（抓无依据声明） | 整段声明是否凭空编造 |
| `GEval`（自定义） | 按自定义 rubric 判分（锚定 golden 答案） | 精确到数字/事实的正确性 |

> ⚠️ 经验提示：`FaithfulnessMetric` 分数粒度较粗（0 / 0.5 / 1 档），对「单个数字
> 错误」通常落在 0.5 中间档；**精确抓数字幻觉请用 `GEval` 并锚定 `expected_output`**。

## 用例语义约定

- **正向用例**（正确回答）：用 `assert_test(...)`，期望分数 >= 阈值，失败 = agent 有问题。
- **反向用例**（幻觉回答）：用 `metric.measure(...)` + 断言 `score <= 阈值`，目的
  是验证「评判器能识别错误」，而不是验证 agent 答对。

## 下一步扩展

- L1 工具单测（`generate_markdown` 路径穿越、`execute_sql_query` SQL 安全）
- L2 工具调用正确性（`ToolCorrectnessMetric`）
- L3 编排/路由（`TaskCompletionMetric` + 轨迹断言）
- L4 全套报告质量（`Faithfulness` + `AnswerRelevancy` + 自定义 `GEval` rubric）
