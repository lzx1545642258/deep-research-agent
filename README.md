<div align="center">

<!-- TODO: 替换为项目 logo（建议尺寸 ~200x200，PNG 透明背景） -->
![Deep Multi-Agent Research Logo](docs/images/logo.png)

# [Deep Multi-Agent Research · 深度研搜](https://github.com/LZX0719-Hub/deep-research-agent)

一个基于 **DeepAgents** 的对话式多智能体研究系统，用于垂直领域（如医药）深度调研：
融合**网络搜索、MySQL 业务数据库、RAGFlow 企业知识库**三类信息源，由主智能体统一调度，
最终产出调研报告（Markdown / PDF）。

</div>

> 前端为 React 对话界面，后端为 FastAPI + DeepAgents 多智能体编排，并配套一套完整的分层评测体系。

---

## ✨ 核心特性

- **多智能体编排**：一个主智能体（研究负责人）调度三个专家助手
  - `网络搜索助手` — 检索互联网公开信息（Tavily）
  - `数据库查询助手` — 查询企业 MySQL 业务数据
  - `RAGFlow助手` — 检索企业内部非结构化文档
- **报告生成**：综合多源信息，生成 Markdown 文档并可转 PDF
- **实时进度**：WebSocket 推送任务进度、子智能体调用、工具执行轨迹
- **多会话并发**：每个会话独立任务状态与连接，可并行运行多个调研任务
- **分层评测体系**：基于 DeepEval 的四层评测（工具 / 调用 / 编排 / 质量），能抓幻觉、测路由、验安全

---

## 📸 界面预览

<!-- TODO: 替换为真实体验的界面截图（建议尺寸 ~1200x700，PNG） -->
![深研多智能体真实体验界面](docs/images/screenshot.png)

---

## 🏗️ 架构

<!-- TODO: 替换为架构图（PNG，建议宽度约 1200px） -->
![系统架构图](docs/images/architecture.png)

### 各层职责

**① 前端（React + Vite）**

- 对话界面：多会话并发，每个会话独立任务状态与 WebSocket 连接
- 实时进度：通过 WebSocket 接收子智能体调用、工具执行、任务结果等事件
- 产物浏览：展示并下载 agent 生成的 Markdown / PDF 报告

**② 后端接口层（FastAPI）**

HTTP 接口只做轻量调度，收到任务后立即返回 `thread_id`，真实执行放入后台 `asyncio.Task`：

| 接口 | 作用 |
|------|------|
| `POST /api/task` | 启动一次调研任务（返回 thread_id） |
| `POST /api/task/{id}/cancel` | 取消指定会话的任务 |
| `POST /api/upload` | 上传附件（按会话隔离保存） |
| `GET /api/files` | 列出产物目录文件 |
| `GET /api/download` | 下载产物文件 |
| `WS /ws/{thread_id}` | WebSocket 实时推送进度事件 |

**③ 主智能体（DeepAgent）**

作为「研究负责人」，负责：理解任务 → 规划步骤 → 调度合适的子智能体 → 汇总结果 → 生成报告。
每个任务用独立的 `thread_id` + 会话目录，`checkpointer` 保存会话记忆；内存型记忆（`InMemorySaver`）。

**④ 三个专家助手**

| 子智能体 | 负责 | 工具 |
|---------|------|------|
| 网络搜索助手 | 互联网公开信息 | `internet_search`（Tavily） |
| 数据库查询助手 | 企业业务数据库 | `list_sql_tables` / `get_table_data` / `execute_sql_query` |
| RAGFlow 助手 | 企业非结构化文档 | `get_assistant_list` / `create_ask_delete` |

### 关键设计

- **执行与接口解耦**：HTTP 接口立即返回，真实执行在后台协程中，进度通过 `monitor` 经 WebSocket 推送（见 `app/api/monitor.py`）。
- **会话隔离**：`ContextVar` 在任务开始时写入会话目录/thread_id，结束时清理，避免并发任务串线。
- **产物隔离**：每个会话独立工作目录 `app/output/session_{thread_id}/`，互不覆盖。

## 🛠️ 技术栈

| 层 | 技术 |
|----|------|
| 前端 | React 18 + Vite 5 + Ant Design + Zustand + React Router |
| 后端 | FastAPI + Uvicorn + DeepAgents + LangChain/LangGraph |
| LLM | DeepSeek（兼容 OpenAI 协议） |
| 数据源 | MySQL、Tavily、RAGFlow |
| 评测 | DeepEval + pytest（LLM-as-judge） |
| 包管理 | uv（Python）、npm（前端） |

---

## 🚀 快速开始

> 要求：Python 3.12、Node.js 18+、Docker（用于 MySQL）

### 1. 准备依赖服务

```bash
# 启动 MySQL（含初始化好的医药业务数据：药品/库存/销售）
cd docker
docker compose up -d
```

> MySQL 默认映射端口 `3307`（避免与本机 3306 冲突）。初始化 SQL 在 `docker/mysql/mysql.sql`，
> 含 50 种药品、150 条库存、100 条销售记录。

RAGFlow 与 Tavily 需要外部服务，配置见下文「配置」。

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入真实配置（见「配置」章节）
```

### 3. 安装并启动后端

```bash
# 用 uv 安装依赖到 .venv
uv sync

# 启动 FastAPI（:8000）
source .venv/bin/activate
uvicorn app.api.server:app --host 0.0.0.0 --port 8000 --reload
```

后端 API 文档：http://localhost:8000/docs

### 4. 安装并启动前端

```bash
cd frontend
npm install
npm run dev
```

访问前端：http://localhost:5173

> 前端 Vite 已配置代理，将 `/api` 与 `/ws` 转发到后端 `:8000`，开发环境前后端各自启动即可联调。

---

## ⚙️ 配置

配置集中在根目录 `.env`（已 gitignore，模板见 `.env.example`）：

| 分类 | 字段 | 说明 |
|------|------|------|
| LLM | `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `LLM_MODEL` | 业务模型（默认 DeepSeek） |
| 网络搜索 | `TAVILY_API_KEY` | Tavily 搜索 API Key |
| 知识库 | `RAGFLOW_API_URL` / `RAGFLOW_API_KEY` | RAGFlow 服务地址与 Key |
| 数据库 | `MYSQL_USER/PASSWORD/DATABASE/HOST/PORT` 等 | MySQL 连接（`DATABASE=deepsearch_db`） |
| **评测裁判** | `JUDGE_BASE_URL` / `JUDGE_API_KEY` / `JUDGE_MODEL` | LLM-as-judge 裁判模型（与业务模型解耦） |

> 裁判模型用独立的 `JUDGE_*` 字段，便于单独升级/切换裁判模型而不影响线上业务模型。

---

## 📂 目录结构

```
deep-research-agent/
├── app/                      # 后端（FastAPI + 多智能体）
│   ├── agent/                # 主智能体 + 三个子智能体
│   │   ├── main_agent.py     # 主智能体组装与执行入口 (run_deep_agent)
│   │   ├── llm.py            # LLM 初始化
│   │   ├── prompts.py        # 提示词加载
│   │   └── subagents/        # 网络/数据库/RAGFlow 三个子智能体
│   ├── api/                  # FastAPI 接口层
│   │   ├── server.py         # task/upload/websocket 接口入口
│   │   ├── monitor.py        # 工具/助手调用监控 + 事件推送
│   │   └── context.py        # ContextVar 上下文管理
│   ├── tools/                # 工具：搜索/DB/文件读写/报告生成等
│   ├── prompt/               # 提示词 YAML 配置
│   ├── ragflow/              # RAGFlow 配置
│   └── utils/                # 路径解析、Word/PDF 转换等
├── frontend/                 # 前端（React + Vite）
│   └── src/
│       ├── pages/            # 对话页等
│       ├── components/       # 聊天/文件/进度/侧栏组件
│       ├── stores/           # Zustand 状态（会话/任务/UI）
│       ├── hooks/            # 任务编排、WebSocket 等
│       └── api/              # HTTP/WS 客户端
├── evaluation/               # DeepEval 评测体系（见下）
├── docker/                   # MySQL 容器 + 初始化数据
├── examples/                 # 测试文档样例
├── pyproject.toml            # Python 依赖（uv 管理）
└── .env.example              # 环境变量模板
```

---

## 🔬 评测体系（Agent Eval）

多智能体系统输出不确定、可能说谎（幻觉）、可能走错路径，无法靠传统断言验证。因此本项目基于
**DeepEval** 搭建了一套**四层评测体系**，从「工具是否安全」到「最终答案是否可信」逐层把关，
全量 **37 项评测用例**（db 15 / web 8 / ragflow 8 / report 6）。

### 为什么要分四层

把智能体行为拆成一条链路，每层分别判定，才能精确锁定问题出在哪一环：

```
用户提问 ──► L1 工具层 ──► L2 调用层 ──► L3 编排层 ──► L4 结果层
           工具有没有坏    会不会用对工具    派对了人没      答得好不好
```

| 层 | 评测内容 | 数据量 | 判定方式 | 成本 |
|----|---------|--------|---------|------|
| **L1** 工具单元测试 | 工具正确性 + 路径穿越/SQL 注入安全 | 14 | 纯断言，不跑 agent | 秒级，零 LLM |
| **L2** 工具调用正确性 | 是否【有效】调用预期工具（成功且返回非空） | 37 | 真跑 agent + bundle 轨迹断言 | 花业务 token |
| **L3** 编排/路由 | 是否路由到【全部】预期子智能体（集合） | 37 | 真跑 agent + bundle 轨迹断言 | 花业务 token |
| **L4** 端到端质量 | 事实正确性 / 忠实度 / 覆盖度 / 报告质量 | 37 | 真跑 agent + 程序化/LLM 裁判，n 次采样 | 花业务 token + 裁判 token |

> 设计原则：**能确定性判定的绝不用 LLM 判**。
> - DB 题用 `golden_sql` 在线重算标准值 + 数字/名称程序化比对（LLM 仅兜底复核）；
> - 报告题的「文件存在/扩展名/字数/结构」由代码判定，LLM 只评内容质量；
> - RAG 忠实度的「数字编造」由代码判定（校准实验证明 LLM 对编造数字不可靠），LLM 只判语义忠实度；
> - 网络题用逐条 rubric checklist 判覆盖度。

### 采集方式（关键设计）

L2/L3/L4 **一次真跑、多层复用**：eval 侧 runner（`evaluation/runner/agent_runner.py`）
直接消费 LangGraph 的 `astream(subgraphs=True)` 事件流，采集「工具名 + 参数 + 返回内容 +
子智能体调用」落盘为 **RunBundle**（`evaluation/runs/{run_id}/{case_id}.json`）。
不依赖 `app/` 里的 monitor 展示字符串，业务代码零埋点、零改动。

### 裁判校准（先自证再打分）

裁判模型（`JUDGE_MODEL`，默认 `deepseek-v4-pro`，强于被评的 `deepseek-v4-flash`）启用前
必须先过校准：

```bash
.venv/bin/python -m evaluation.judges.calibrate   # 人机一致率 >= 90% 才采信其 L4 分数
```

校准集在 `evaluation/datasets/judge_calibration.py`（正确/幻觉/跑题样例），
其中「编造数字」样例必须判负——旧体系用 `FaithfulnessMetric` 抓数字幻觉，校准证明其对
deepseek 系列裁判不可靠（编造数字也被判 1.0），故改为确定性数字比对。

### 运行评测

```bash
# 一键全量四层（L2/L3/L4 真跑 agent，L4 每用例 n=3 次采样）
.venv/bin/python -m evaluation.run_all

# 只跑某一层
.venv/bin/python -m evaluation.run_all --layer l1   # L1 最快，零成本，可进 CI
.venv/bin/python -m evaluation.run_all --layer l4

# 单跑统一引擎（L2/L3/L4 同源），可按类别/单题/采样次数
.venv/bin/python -m evaluation.run_eval                     # 全量
.venv/bin/python -m evaluation.run_eval --category db       # 只跑某类
.venv/bin/python -m evaluation.run_eval db-001-buprofen-stock  # 只跑某条
.venv/bin/python -m evaluation.run_eval --n 1               # n=1 快速冒烟
```

> 评测依赖需先安装：`uv pip install deepeval pytest`
> 评测依赖外部服务（MySQL / Tavily / RAGFlow），通过 `.env` 配置；某服务不可用时，
> 对应品类用例会 **skip** 而非硬挂（见 `evaluation/checks/health.py`）。

### 报告与统计

- 报告落盘 `evaluation/reports/eval_{run_id}.json`：每用例含 L2/L3 通过率、L4 mean/min/max、
  infra 失败次数、需人工复核标记，以及与上一基线的分数差（Δ）。
- **infra 错误与质量失败分开统计**：超时/工具异常记 infra，不污染质量分。
- 每用例默认 n=3 次采样，阈值判定基于聚合（旧体系单次采样，同题曾出现 0.0↔1.0 翻转）。

### 数据集语义

- **正向用例**（可答）：L4 期望分数 >= 0.5。
- **拒答用例**（`expect: "refusal"`，web/ragflow 各 1-2 条）：检索不到时应明说无资料，
  编造即判负——这是比正向题更能抓幻觉的反向测试。
- **db 题**：`golden_sql` 为唯一权威答案来源，每次评测在线重算（防数据漂移），
  `golden_fact` 仅作展示与离线兜底。

---

## 🧪 其它说明

- **产物目录**：任务生成的报告保存在 `app/output/session_{thread_id}/`；用户上传附件暂存于 `app/updated/`（均已 gitignore）。
- **代码规范**：项目配置了 pre-commit（见 `.pre-commit-config.yaml`）。
- **数据边界**：数据库中的药品名称、库存、销售额、客户等均为模拟数据，仅用于演示，不用于真实经营判断。

---

## 📄 License

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。
