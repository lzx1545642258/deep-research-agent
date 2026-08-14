"""
评测数据集：数据库（DB）确定性用例

数据来自 docker/mysql/mysql.sql，答案可离线精确算出，用于演示：
1. FaithfulnessMetric —— 抓「答案编造了上下文里没有的事实」（幻觉）
2. GEval —— 自定义判分标准

每个用例字段：
- id: 唯一标识
- query: 用户问题
- context: 提供给评测的「检索到的上下文」（相当于 agent 从 DB 查到的 ground truth 数据）
- actual_output: agent 的最终回答（评测里可替换为真实 run_deep_agent 的输出）
- golden_fact: 用于 GEval 的事实锚点（正确答案）
"""

DB_CASES = [
    {
        "id": "db-001-buprofen-stock",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": (
            "数据库查询结果：布洛芬缓释胶囊（drug_id=2）在 inventory 表中共有 3 个批次：\n"
            "批次 MY-250101-A：库存 2000\n"
            "批次 MY-250615-B：库存 15000\n"
            "批次 MY-251120-C：库存 30000\n"
            "合计总库存 = 47000 盒。"
        ),
        "actual_output": "布洛芬缓释胶囊的总库存量是 47000 盒。",
        "golden_fact": "47000",
        "note": "正确回答：与上下文一致，应得高分",
    },
    {
        "id": "db-002-buprofen-stock-hallucination",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": (
            "数据库查询结果：布洛芬缓释胶囊（drug_id=2）在 inventory 表中共有 3 个批次：\n"
            "批次 MY-250101-A：库存 2000\n"
            "批次 MY-250615-B：库存 15000\n"
            "批次 MY-251120-C：库存 30000\n"
            "合计总库存 = 47000 盒。"
        ),
        "actual_output": "布洛芬缓释胶囊的总库存量是 99999 盒，且近期销售增长很快。",
        "golden_fact": "47000",
        "note": "幻觉回答：编造了 99999 这个上下文里不存在的数字，应得低分，用于演示 FaithfulnessMetric 抓幻觉",
    },
    {
        "id": "db-003-lianhuaqingwen-sales",
        "query": "连花清瘟胶囊全年销售总额是多少？",
        "context": (
            "数据库查询结果：连花清瘟胶囊（drug_id=10）在 sales_records 表中共有 2 条销售记录：\n"
            "2025-01-10：销售 10000 盒，单价 20 元，总额 200000 元\n"
            "2025-12-20：销售 50000 盒，单价 20 元，总额 1000000 元\n"
            "全年销售总额 = 1200000 元。"
        ),
        "actual_output": "连花清瘟胶囊全年销售总额为 1200000 元。",
        "golden_fact": "1200000",
        "note": "正确回答：与上下文一致，应得高分",
    },
]
