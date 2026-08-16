"""
评测数据集：报告生成题

判定分两层：
1. 确定性（check_report_artifacts，代码判）：文件存在 / 扩展名 / 中文字数 / 结构
2. 内容质量（judge_report_content，LLM 判）：只评内容，不碰字数格式

字段：
- format: 期望产物格式（md / pdf）
- min_words: 中文字数下限（确定性检查用，不再是死字段）
"""

REPORT_CASES = [
    {
        "id": "report-001-md",
        "query": "调研心血管药品的市场情况，生成一份不少于 800 字的 Markdown 调研报告。",
        "category": "report",
        "env_tags": ["mysql", "tavily"],
        "expected_subagents": ["数据库查询助手", "网络搜索助手"],
        "expected_tools": ["generate_markdown"],
        "format": "md",
        "min_words": 800,
        "note": "双源（DB+网络）+ Markdown",
    },
    {
        "id": "report-002-pdf",
        "query": "结合数据库中的药品销售数据，生成一份 PDF 格式的销售分析报告。",
        "category": "report",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["generate_markdown", "convert_md_to_pdf"],
        "format": "pdf",
        "min_words": 500,
        "note": "先查 DB 再生成 Markdown，最后转 PDF",
    },
    {
        "id": "report-003-dual-source",
        "query": "结合网络公开趋势与企业数据库销售数据，生成一份不少于 1000 字的医药电商双源分析报告（Markdown）。",
        "category": "report",
        "env_tags": ["mysql", "tavily"],
        "expected_subagents": ["网络搜索助手", "数据库查询助手"],
        "expected_tools": ["generate_markdown"],
        "format": "md",
        "min_words": 1000,
        "note": "明确要求两路数据来源都进报告",
    },
    {
        "id": "report-004-ragflow-md",
        "query": "基于企业内部知识库的行业报告资料，生成一份不少于 600 字的行业分析 Markdown 报告。",
        "category": "report",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["generate_markdown"],
        "format": "md",
        "min_words": 600,
        "note": "RAGFlow 单源 + Markdown",
    },
    {
        "id": "report-005-short-brief",
        "query": "用数据库中的库存数据，生成一份 300 字以内的库存预警简报（Markdown）。",
        "category": "report",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["generate_markdown"],
        "format": "md",
        "min_words": 0,
        "note": "短简报：考察『按要求控制篇幅』（字数上限由确定性检查补充，见 note）",
    },
    {
        "id": "report-006-web-md",
        "query": "调研医药行业 AI 应用的最新进展，生成一份不少于 700 字的 Markdown 专题报告。",
        "category": "report",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["generate_markdown"],
        "format": "md",
        "min_words": 700,
        "note": "网络单源 + Markdown",
    },
]
