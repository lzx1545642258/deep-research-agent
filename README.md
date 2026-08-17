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

多智能体系统输出不确定、可能产生幻觉、也可能走错执行路径，无法靠传统断言验证。因此本项目搭建了一套**四层评测体系**，从「工具是否安全」到「最终答案是否可信」逐层把关，共 **37 项评测用例**（数据库 15 / 网络搜索 8 / 知识库 8 / 报告生成 6）。

### 为什么分四层

把智能体行为拆成一条链路，每层只回答一个问题，问题出在哪一环一目了然：

```
用户提问 ──► L1 工具层 ──► L2 调用层 ──► L3 编排层 ──► L4 结果层
           工具有没有坏    会不会用对工具    派对了人没      答得好不好
```

| 层 | 评测内容 | 判定方式 |
|----|---------|---------|
| L1 工具单元测试 | 工具正确性、路径穿越防护、SQL 只读白名单（14 项） | 纯断言，不跑 agent，零 LLM |
| L2 工具调用 | 是否【有效】调用了预期工具（成功且返回非空） | 真跑 agent + 轨迹断言 |
| L3 编排路由 | 是否路由到了【全部】预期子智能体 | 真跑 agent + 轨迹断言 |
| L4 结果质量 | 事实正确性 / 忠实度 / 覆盖度 / 报告质量 | 真跑 agent + 程序化或 LLM 裁判，多次采样 |

### 设计原则：能确定性判定的绝不用 LLM 判

不同题型「好答案」的定义不同，判法也不同：

- **数据库题**：有唯一标准答案，属于客观的等号问题。评测时用标准 SQL 在线重算标准答案，再与 agent 答案中的数字、名称精确比对——全程由代码判定，不需要 LLM；
- **报告题**：文件是否存在、格式是否正确、字数是否达标、结构是否完整，由代码判定；只有「内容写得好不好」这一主观维度才交给 LLM 裁判；
- **知识库题**：核心看「忠实度」——答案里的每个数字、观点是否都能在检索到的资料里找到依据，由 LLM 裁判逐条核对验证；
- **网络题**：核心看「覆盖度」——题目要求的要点（市场规模、政策、竞争格局等）有没有都讲到，由 LLM 逐条打勾、代码算比例。

### 关键设计：一次真跑、多层复用

L2 / L3 / L4 不是三份不同的题，而是对同一份 37 道题从三个角度各判一遍。评测时让 agent **只跑一遍**，把完整执行过程（用了什么工具、传了什么参数、返回了什么、最后答了什么、生成了什么文件）录成一份结构化证据包，之后 L2 / L3 / L4 都从这份证据包里离线判定——不重复跑 agent，且三层结果可归因到同一次执行。

这套采集直接消费底层框架的事件流，不依赖业务代码里的任何埋点，业务侧零改动。

### 裁判校准：先自证，再打分

L4 的裁判本身也是一个 LLM（默认 deepseek-v4-pro，强于被评模型）。它正式打分前必须先通过校准：用一批人工标注「已知对错」的样例（正确 / 幻觉 / 跑题各若干条）考它，人机一致率达到 90% 才采信它的分数，否则不得用于 L4 打分。

这套校准机制曾实打实拦下过问题：初版使用的忠实度指标只判断「答案与上下文是否矛盾」，因此放过了「方向一致、但数字是编造的」这类回答（凭空编造的 65%、7800 点被判了满分）。被校准拦下后，我们把判分规则改为「逐条核对每个具体数字是否在上下文中」，才达到 100% 一致率。

### 实际评测结果

以下为真实运行 agent（非 mock）得到的结果。L2 / L3 / L4 的 37 道题**每道题默认采样 3 次**：L4 分数取 3 次的平均，通过与否按 3 次聚合判定；**pass^k 衡量 k 次采样是否全部通过**（全部通过才算稳定）。

| 层 / 类别 | 结果（3 次采样聚合） |
|-----------|------|
| L1 工具单元测试 | ✅ 14/14 |
| L2 工具调用 | ✅ 满分（37 题均正确调用预期工具） |
| L3 编排路由 | ✅ 满分（37 题均路由到全部预期子智能体） |
| L4 数据库题 | ✅ 15/15，数字全部正确 |
| L4 网络题 | ✅ 覆盖度达标（含「搜不到就明说」的拒答题） |
| L4 报告题 | ✅ 文件、格式、字数、内容均达标 |
| L4 知识库题 | ✅ 大部分通过；仅个别题目 pass^k 不满足（3 次采样未全过），集中在「越界搜网络」「拒答不稳定」两个短板 |

### 暴露出的 agent 短板

评测最有价值之处，在于它照出了 agent 的真实问题，而非「全绿好看」：

1. **知识库限定题总爱越界搜网络**：题目明确要求「只查内部知识库」时，agent 仍会去调网络搜索，并把网络搜来的数据混进「知识库结果」，甚至把网络数据包装成知识库来源；
2. **拒答行为不稳定**：当知识库里没有答案时，agent 有时能诚实地说「没有相关资料」，有时却会编造出具体数字。

这两类问题都集中在「知识库忠实度」这条能力上，是后续优化最直接的抓手（例如在主提示词中强化「题目限定只查知识库时禁止调用网络搜索」）。

### 如何运行

```bash
# 一键全量四层（L2/L3/L4 真跑 agent，L4 每道题多次采样）
.venv/bin/python -m evaluation.run_all

# 只跑某一层
.venv/bin/python -m evaluation.run_all --layer l1   # L1 最快，零成本，可进 CI
.venv/bin/python -m evaluation.run_all --layer l4   # 只跑 L4 端到端质量

# 裁判先自证（单独跑校准，人机一致率 >= 90% 才采信其分数）
.venv/bin/python -m evaluation.judges.calibrate

# 只跑某一类 / 某一道题 / 指定采样次数
.venv/bin/python -m evaluation.run_eval --category db
.venv/bin/python -m evaluation.run_eval db-001-buprofen-stock
.venv/bin/python -m evaluation.run_eval --n 1   # 快速冒烟；正式评测默认 n=3
```

> 评测依赖需先安装：`uv pip install deepeval pytest`。
> 评测依赖 MySQL / Tavily / RAGFlow 三个外部服务，通过 `.env` 配置；某服务不可用时，对应题型的用例会自动跳过，不会误判为失败。

### 结果生成在哪里

- **成绩单**：`evaluation/reports/eval_<时间戳>.json` —— 每道题的各层通过率、L4 平均分 / 最高最低分、**pass^k 稳定率**（k 次采样是否全部通过）、需人工复核标记，以及与上一轮基线对比的分数差；
- **轨迹证据包**：`evaluation/runs/<run_id>/<case_id>.json` —— 每道题的完整执行过程（工具调用、参数、返回内容、子智能体调用、最终回答、生成的文件清单），可用于事后复核任何一道题的判分依据。

成绩单与证据包均为**每次评测全新生成**（文件名带时间戳），历史结果会保留，不会被覆盖。

---

## 🧪 其它说明

- **产物目录**：任务生成的报告保存在 `app/output/session_{thread_id}/`；用户上传附件暂存于 `app/updated/`（均已 gitignore）。
- **代码规范**：项目配置了 pre-commit（见 `.pre-commit-config.yaml`）。
- **数据边界**：数据库中的药品名称、库存、销售额、客户等均为模拟数据，仅用于演示，不用于真实经营判断。

---

## 📄 License

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。
