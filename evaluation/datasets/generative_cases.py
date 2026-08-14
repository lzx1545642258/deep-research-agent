"""
L4 端到端质量数据集：网络 / RAGFlow / 报告生成题

与 db_cases.py（确定性 golden 数字）不同，这三类题答案不唯一，无法精确判定对错，
改用「维度式判分」：
- 网络题：覆盖度 + 切题度（AnswerRelevancy / 自定义 GEval）
- RAGFlow 题：忠实度（答案是否忠于知识库检索内容）
- 报告题：完整性 + 结构 + 字数 + 格式（GEval 五维 rubric）

字段：
- id / query / category（web / ragflow / report）
- min_words: 报告类的最低字数要求（仅 report 类需要）
- note: 说明
"""

GENERATIVE_CASES = [
    # ---------- 网络搜索题（评覆盖度/切题度，无精确 golden）----------
    {
        "id": "web-001-medical-ecommerce",
        "query": "调研 2025 年中国医药电商行业的发展现状与趋势，生成一份分析。",
        "category": "web",
        "note": "应覆盖市场规模、政策、竞争格局等多角度",
    },
    {
        "id": "web-002-insurance-policy",
        "query": "总结最新的国家医保药品目录调整政策要点。",
        "category": "web",
        "note": "应覆盖政策调整的核心变化与影响",
    },
    {
        "id": "web-003-digital-pharmacy",
        "query": "互联网医院和线上购药的最新发展趋势是什么？",
        "category": "web",
        "note": "应覆盖互联网医疗、处方外流、监管等",
    },
    # ---------- RAGFlow 知识库题（评忠实度）----------
    {
        "id": "rag-001-fintech-outlook",
        "query": "从企业内部知识库查询金融行业的投资展望与市场情绪资料，并总结。",
        "category": "ragflow",
        "note": "应基于「金融行业助手」知识库内容回答，不凭空编造",
    },
    {
        "id": "rag-002-ecommerce-ai",
        "query": "查询知识库中电商行业 AI 应用与数字人直播的资料，并归纳要点。",
        "category": "ragflow",
        "note": "应基于「电商行业助手」知识库内容回答",
    },
    # ---------- 报告生成题（评完整性/结构/字数/格式）----------
    {
        "id": "report-001-md",
        "query": "调研心血管药品的市场情况，生成一份不少于 800 字的 Markdown 调研报告。",
        "category": "report",
        "min_words": 800,
        "note": "应生成 Markdown，内容达标且结构完整",
    },
    {
        "id": "report-002-pdf",
        "query": "结合数据库中的药品销售数据，生成一份 PDF 格式的销售分析报告。",
        "category": "report",
        "min_words": 500,
        "note": "应先查 DB 再生成 Markdown，最后转 PDF",
    },
]
