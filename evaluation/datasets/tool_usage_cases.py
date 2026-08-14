"""
L2 工具调用正确性数据集（多数据源）

在 db_cases.py 之外，补充「网络搜索」与「RAGFlow 知识库」两类工具链用例。
每个用例标注 expected_subagent 与 expected_tools，用于轨迹断言。

工具链契约（来自 app/prompt/prompts.yml）：
- 网络搜索助手：应调用 internet_search（网络搜索工具）
- RAGFlow助手：应先 get_assistant_list 再 create_ask_delete
- 数据库查询助手：应 list_sql_tables → get_table_data → execute_sql_query
"""

TOOL_USAGE_CASES = [
    # ---------- 网络搜索工具链 ----------
    {
        "id": "tool-web-001",
        "query": "搜索 2025 年医药行业市场规模相关信息。",
        "expected_subagent": "网络搜索助手",
        "expected_tools": ["internet_search"],
    },
    {
        "id": "tool-web-002",
        "query": "检索最新的医保改革政策新闻。",
        "expected_subagent": "网络搜索助手",
        "expected_tools": ["internet_search"],
    },
    # ---------- RAGFlow 工具链 ----------
    {
        "id": "tool-rag-001",
        "query": "从知识库查询金融行业投资展望相关资料。",
        "expected_subagent": "RAGFlow助手",
        "expected_tools": ["get_assistant_list", "create_ask_delete"],
    },
    {
        "id": "tool-rag-002",
        "query": "查询电商行业 AI 应用相关的内部资料。",
        "expected_subagent": "RAGFlow助手",
        "expected_tools": ["get_assistant_list", "create_ask_delete"],
    },
    # ---------- 数据库工具链（已有 db_cases 覆盖，这里补一条代表性）----------
    {
        "id": "tool-db-001",
        "query": "查询药品阿莫西林的库存情况。",
        "expected_subagent": "数据库查询助手",
        "expected_tools": ["list_sql_tables", "execute_sql_query"],
    },
]
