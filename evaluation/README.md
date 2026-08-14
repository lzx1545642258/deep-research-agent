# 评测体系（DeepEval）

基于 [DeepEval](https://deepeval.com/) 的四层 agent 评测体系，用于量化深研多智能体的
工具正确性、编排路由、事实正确性与忠实度（抓幻觉）。

## 四层评测总览

| 层 | 评什么 | 是否用 LLM | 数据量 | 入口 |
|----|--------|-----------|--------|------|
| **L1** 工具单元测试 | 工具函数正确性 + 安全性（路径穿越/SQL 注入） | ❌ 否 | 14 用例 | `test_tools.py` |
| **L2** 工具调用正确性 | 子智能体是否用对工具、路由到正确助手 | ❌ 轨迹断言 | 16 条（DB 11 + 网络 2 + RAGFlow 2 + DB 1） | `test_tool_usage.py` |
| **L3** 编排/路由 | 主智能体是否正确分派子智能体 | ❌ 轨迹断言 | 10 条（DB/网络/RAGFlow/混合） | `test_orchestration.py` |
| **L4** 端到端质量 | 最终答案/报告质量 | ✅ LLM-judge | 19 条（DB 12 + 网络 3 + RAGFlow 2 + 报告 2） | `run_agent_eval.py` |

## 目录结构

```
evaluation/
├── judge.py                  # 裁判模型配置：读取 .env 的 JUDGE_* 字段
├── trace_parser.py           # 解析 monitor 轨迹为结构化工具/助手调用序列
├── run_all.py                # 统一评测入口（一键跑四层）
├── run_agent_eval.py         # L4 真实 agent 评测（真跑 + 裁判打分）
├── datasets/
│   ├── db_cases.py           # DB 确定性用例（12 条，golden 离线可算）
│   ├── tool_usage_cases.py   # 网络/RAGFlow 工具链用例（5 条）
│   ├── generative_cases.py   # 网络/RAGFlow/报告生成题（7 条）
│   └── orchestration_cases.py# 路由用例（10 条，标注 expected_subagent）
├── test_tools.py             # L1 工具单测
├── test_tool_usage.py        # L2 工具调用正确性
├── test_orchestration.py     # L3 编排/路由
└── test_db_eval.py           # 离线演示（手写答案验证裁判能力）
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

### 一键全量（在项目根目录）

```bash
# 全量四层（L2/L3/L4 真跑 agent，约 15-20 分钟 + token 成本）
.venv/bin/python -m evaluation.run_all

# 只跑某一层
.venv/bin/python -m evaluation.run_all --layer l1   # 最快，零 LLM，可进 CI
.venv/bin/python -m evaluation.run_all --layer l2
.venv/bin/python -m evaluation.run_all --layer l3
.venv/bin/python -m evaluation.run_all --layer l4
```

### 分项运行

```bash
# L1：工具单测（确定性，零 LLM）
.venv/bin/python -m pytest evaluation/test_tools.py -v

# L2：工具调用正确性（真跑 agent + 轨迹断言）
.venv/bin/python -m pytest evaluation/test_tool_usage.py -v

# L3：编排/路由（真跑 agent + 轨迹断言）
.venv/bin/python -m pytest evaluation/test_orchestration.py -v

# L4：端到端质量（真跑 agent + LLM 裁判）
.venv/bin/python -m evaluation.run_agent_eval

# 离线演示：验证裁判能力（手写答案，快、无成本）
.venv/bin/python -m pytest evaluation/test_db_eval.py -v
```

> 真实评测（L2/L3/L4）会实际调用 LLM 与 MySQL/网络工具，需确保 `.env` 业务模型
> 配置正确、MySQL 已启动；结果落盘到 `evaluation/reports/`（已 gitignore）。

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

## 轨迹收集约定（L2/L3 依赖）

- `run_deep_agent(..., collect_trace=True)` 返回 `(最终结果, 轨迹列表)`。
- 轨迹是 monitor 事件的列表，每项含 `event`（tool_start / assistant_call / ...）、
  `message`、`data`、`timestamp`。
- `trace_parser.py` 负责把轨迹转成结构化序列，供评测断言使用。
