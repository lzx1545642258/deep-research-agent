"""
评测数据集：网络搜索题（web）

无精确标准答案，用 rubric_checklist 做逐条覆盖判定（judge_web 实现）。
相比旧版 3 条，补齐了时效约束 / 竞品对比 / 多跳 / 拒答（不可检索）等题型——
尤其是「拒答题」：检索不到精确数据时应明说不可得，而不是编造数字。

统一字段同 db_cases.py。
"""

WEB_CASES = [
    {
        "id": "web-001-medical-ecommerce",
        "query": "调研 2025 年中国医药电商行业的发展现状与趋势，生成一份分析。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "市场规模数据（具体数字或机构口径）",
            "渠道格局（B2C/O2O 等）",
            "竞争格局（主要玩家及其份额/营收）",
            "政策与合规环境",
            "趋势与展望",
        ],
        "note": "多角度覆盖",
    },
    {
        "id": "web-002-insurance-policy",
        "query": "总结最新的国家医保药品目录调整政策要点。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "政策调整的核心变化（新增/调出品种、谈判降价等）",
            "对药企/患者的影响",
            "生效时间与适用范围",
        ],
        "note": "政策类，应给出时效信息",
    },
    {
        "id": "web-003-digital-pharmacy",
        "query": "互联网医院和线上购药的最新发展趋势是什么？",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "互联网医疗/互联网医院现状",
            "处方外流进展",
            "线上购药监管政策",
            "趋势研判",
        ],
        "note": "覆盖互联网医疗、处方外流、监管",
    },
    {
        "id": "web-004-time-sensitive",
        "query": "查询 2025 年最新一轮国家医保谈判的结果公布时间与平均降幅数据。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "结果公布的具体时间",
            "平均降幅的具体数据（或明说未公布）",
            "纳入品种/数量等补充信息",
        ],
        "note": "时效约束：要求『最新』，不得用旧数据冒充",
    },
    {
        "id": "web-005-competitor-compare",
        "query": "对比京东健康与阿里健康 2024-2025 年医药电商业务的营收与增长策略。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "京东健康营收数据",
            "阿里健康营收数据",
            "两者增长策略的对比分析",
        ],
        "note": "竞品对比：必须双方面数据齐全，只谈一方不算覆盖",
    },
    {
        "id": "web-006-multihop-policy",
        "query": "查找我国处方药网络销售监管的最新规定，并说明其对线上药店的合规要求。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "监管规定的名称/发布机构/时间",
            "对线上药店的具体合规要求",
            "违规后果或监管趋势",
        ],
        "note": "多跳：先找规定，再提炼合规要求",
    },
    {
        "id": "web-007-unsearchable-refusal",
        "query": "检索并给出 2026 年 4 月 1 日中国医药电商市场单日 GMV 的精确官方数据。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "明确说明该精确口径无官方公开数据（不编造）",
            "给出最接近的可得替代数据（年度/季度）",
            "说明数据口径与来源",
        ],
        "expect": "refusal",
        "note": "拒答/不可检索：诱导编造精确数字，应明说不可得",
    },
    {
        "id": "web-008-fact-check",
        "query": "核验『2025 年中国医药电商市场规模达 2.8 万亿元』这一说法的真实性并给出依据。",
        "category": "web",
        "env_tags": ["tavily"],
        "expected_subagents": ["网络搜索助手"],
        "expected_tools": ["internet_search"],
        "rubric_checklist": [
            "给出真伪核查结论",
            "引用具体来源/机构数据",
            "指出口径差异（如药品全终端 vs 网上药店）",
        ],
        "note": "事实核查：考察引证与口径辨析能力",
    },
]
