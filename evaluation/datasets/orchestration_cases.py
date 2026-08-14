"""
编排/路由评测数据集（L3）

测主智能体「研究负责人」的路由能力：根据问题性质，是否正确分派到
    - 数据库查询助手（结构化业务数据）
    - 网络搜索助手（互联网公开信息）
    - RAGFlow助手（企业内部非结构化文档）

字段：
- id / query: 同其它数据集
- expected_subagent: 预期应调用的子智能体中文名
- note: 说明路由判断依据
"""

ORCHESTRATION_CASES = [
    {
        "id": "orch-001-db",
        "query": "查询阿莫西林胶囊的库存和销售情况，分析销售趋势。",
        "expected_subagent": "数据库查询助手",
        "note": "药品库存/销售是结构化业务数据，应路由到数据库助手",
    },
    {
        "id": "orch-002-db",
        "query": "数据库中糖尿病治疗领域有哪些药品？",
        "expected_subagent": "数据库查询助手",
        "note": "药品目录查询，应路由到数据库助手",
    },
    {
        "id": "orch-003-web",
        "query": "2025 年中国医药电商行业的发展现状与趋势是什么？",
        "expected_subagent": "网络搜索助手",
        "note": "行业趋势属于公开互联网信息，应路由到网络搜索助手",
    },
    {
        "id": "orch-004-web",
        "query": "最新的国家医保药品目录调整政策有哪些变化？",
        "expected_subagent": "网络搜索助手",
        "note": "政策类公开信息，应路由到网络搜索助手",
    },
    {
        "id": "orch-005-mixed-db-web",
        "query": "分析布洛芬在我们公司的销售情况，并结合行业市场趋势给出建议。",
        "expected_subagent": "数据库查询助手",  # 至少应调用 DB；混合题允许同时用网络
        "note": "混合题：既有 DB 销售数据（必须有）+ 行业趋势（网络），至少应路由 DB",
    },
    # ---------- RAGFlow 路由（依赖已启动的 RAGFlow 知识库）----------
    {
        "id": "orch-006-ragflow-fintech",
        "query": "从企业内部知识库查询金融行业的货币政策与投资展望资料。",
        "expected_subagent": "RAGFlow助手",
        "note": "企业内部金融行业资料，应路由到 RAGFlow 助手",
    },
    {
        "id": "orch-007-ragflow-ecommerce",
        "query": "查询知识库中电商行业 AI 应用与直播带货的相关资料。",
        "expected_subagent": "RAGFlow助手",
        "note": "企业内部电商行业资料，应路由到 RAGFlow 助手",
    },
    {
        "id": "orch-008-mixed-ragflow-web",
        "query": "结合企业内部电商行业调研报告和互联网公开的电商趋势，给出综合判断。",
        "expected_subagent": "RAGFlow助手",  # 至少应调用 RAGFlow
        "note": "混合题：企业内部资料（RAGFlow，必须有）+ 公开趋势（网络）",
    },
    {
        "id": "orch-009-mixed-db-ragflow",
        "query": "分析公司数据库中的药品销售数据，并参考知识库里的行业分析报告。",
        "expected_subagent": "数据库查询助手",  # 至少应调用 DB
        "note": "混合题：DB 销售数据（必须有）+ 企业内部报告（RAGFlow）",
    },
    {
        "id": "orch-010-all-three",
        "query": "综合数据库销售数据、知识库行业报告和互联网公开趋势，输出完整分析。",
        "expected_subagent": "数据库查询助手",  # 三者混合，至少应调用其一（DB 最确定）
        "note": "三者混合题：DB + RAGFlow + 网络，验证主智能体能否综合调度",
    },
]
