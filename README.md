# Deep Research Agent · 深度调研助手

一个基于 **DeepAgents** 的对话式多智能体研究系统，用于金融医药电商领域的深度调研：
融合**网络搜索、MySQL 业务数据库、RAGFlow 企业知识库**三类信息源，由主智能体统一调度，
最终产出调研报告（Markdown / PDF）。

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

## 🏗️ 架构

```
┌──────────────┐     HTTP + WebSocket     ┌─────────────────────────────┐
│   前端 React  │ ◄──────────────────────► │   后端 FastAPI (app/api)    │
│  (frontend/)  │                          │  Task / Upload / WS 接口    │
└──────────────┘                          └──────────┬──────────────────┘
                                                      │ 调度
                                           ┌──────────▼──────────────────┐
                                           │  主智能体 (DeepAgent)        │
                                           │  app/agent/main_agent.py    │
                                           └──┬─────────┬─────────┬──────┘
                                              │         │         │
                                     ┌────────▼──┐ ┌────▼────┐ ┌──▼───────┐
                                     │ 网络搜索   │ │ 数据库  │ │ RAGFlow  │
                                     │ (Tavily)   │ │ (MySQL) │ │ 知识库   │
                                     └───────────┘ └─────────┘ └──────────┘
```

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

基于 **DeepEval** 的四层评测，全量 59 项评测用例，详见 [`evaluation/README.md`](evaluation/README.md)。

| 层 | 内容 | 数据量 | 是否用 LLM |
|----|------|--------|-----------|
| **L1** 工具单元测试 | 工具正确性 + 路径穿越/SQL 注入安全 | 14 | ❌ |
| **L2** 工具调用正确性 | 路由 + 工具链正确性（轨迹断言） | 16 | ❌ |
| **L3** 编排/路由 | 主智能体正确分派子智能体 | 10 | ❌ |
| **L4** 端到端质量 | 答案事实正确性 / 忠实度 / 报告质量 | 19 | ✅ LLM-judge |

### 运行评测

```bash
# 一键全量四层（L2/L3/L4 真跑 agent，约 15-20 分钟 + token 成本）
.venv/bin/python -m evaluation.run_all

# 只跑某一层（L1 最快，零成本，可进 CI）
.venv/bin/python -m evaluation.run_all --layer l1

# 单跑 L4 端到端（真实 agent + 裁判打分）
.venv/bin/python -m evaluation.run_agent_eval
```

> 评测依赖需先安装：`uv pip install deepeval pytest`

---

## 🧪 其它说明

- **产物目录**：任务生成的报告保存在 `app/output/session_{thread_id}/`；用户上传附件暂存于 `app/updated/`（均已 gitignore）。
- **代码规范**：项目配置了 pre-commit（见 `.pre-commit-config.yaml`）。
- **数据边界**：数据库中的药品名称、库存、销售额、客户等均为模拟数据，仅用于演示，不用于真实经营判断。

---

## 📄 License

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。
