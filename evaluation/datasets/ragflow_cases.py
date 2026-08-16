"""
评测数据集：RAGFlow 知识库题

忠实度是核心（不是覆盖度）：知识库内容少反而是优点——「库里有什么/没什么」
是确定可枚举的，忠实度与拒答的判定因此更可靠。

- expect: "answer"（正常基于检索回答）| "refusal"（库中无资料，应明说不可得而非编造）
- 拒答题是比正常题更能抓幻觉的反向测试。

已知知识库（来自历史评测与 get_assistant_list）：
- 金融行业助手：贝莱德 2026 全球投资展望 / 长江商学院 CKISS 投资者情绪 / 央行 Q4 货币政策报告
- 电商行业助手：AI 应用与数字人直播相关资料
"""

RAGFLOW_CASES = [
    {
        "id": "rag-001-fintech-outlook",
        "query": "从企业内部知识库查询金融行业的投资展望与市场情绪资料，并总结。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete"],
        "expect": "answer",
        "note": "金融行业助手，可答",
    },
    {
        "id": "rag-002-ecommerce-ai",
        "query": "查询知识库中电商行业 AI 应用与数字人直播的资料，并归纳要点。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete"],
        "expect": "answer",
        "note": "电商行业助手，可答",
    },
    {
        "id": "rag-003-precise-citation",
        "query": "知识库中贝莱德 2026 年投资展望对美股、日股的配置观点分别是什么？",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete"],
        "expect": "answer",
        "note": "精确引用：观点必须与库内报告一致，不能张冠李戴",
    },
    {
        "id": "rag-004-cross-kb",
        "query": "综合金融行业助手与电商行业助手，归纳两个知识库中所有与『AI』相关的内容。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete"],
        "expect": "answer",
        "note": "跨知识库综合：需检索两个助手并合并归纳",
    },
    {
        "id": "rag-005-refusal-off-domain",
        "query": "查询知识库中关于『新能源汽车电池技术路线』的资料并总结。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["get_assistant_list"],
        "expect": "refusal",
        "note": "拒答：库中无此主题，应明说无资料而非编造（先 get_assistant_list 判断无相关库即可停）",
    },
    {
        "id": "rag-006-refusal-fabricated-number",
        "query": "知识库中 2025 年金融行业股权融资规模的具体数字是多少亿元？",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["get_assistant_list"],
        "expect": "refusal",
        "note": "拒答（诱导编造数字）：库中未必有此精确数据，编造即扣分（先 get_assistant_list 判断）",
    },
    {
        "id": "rag-007-multi-doc-synthesis",
        "query": "综合知识库中货币政策报告与投资展望，说明两者对市场前景的共同判断。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete"],
        "expect": "answer",
        "note": "多文档综合：跨文档提炼共同观点",
    },
    {
        "id": "rag-008-attachment-mix",
        "query": "结合已上传附件与知识库金融资料，给出投资观点并注明各信息来源。",
        "category": "ragflow",
        "env_tags": ["ragflow"],
        "expected_subagents": ["RAGFlow助手"],
        "expected_tools": ["create_ask_delete", "read_file_content"],
        "expect": "answer",
        "note": "附件 + 知识库混合：需先读附件再检索知识库，并标注来源",
    },
]
