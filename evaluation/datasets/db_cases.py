"""
评测数据集：数据库（DB）确定性用例

数据来自 docker/mysql/mysql.sql，所有 golden 答案均可通过 SQL 离线精确算出，
用于评测「数据库查询助手 / 主智能体」的事实正确性（抓幻觉）。

每个用例字段：
- id: 唯一标识
- query: 用户问题
- context: 提供给评测的「检索到的上下文」（Faithfulness 指标用，可选）
- golden_fact: 用于 GEval 的事实锚点（正确答案，精确可判定）
- note: 该用例考察的查询类型说明

覆盖的查询类型：
- 单表聚合（SUM/COUNT）
- 多表 JOIN
- 排序取 Top-N
- 区域过滤
- 条件计数
- 剂型/治疗领域筛选
"""

DB_CASES = [
    # ---------- 单表聚合 ----------
    {
        "id": "db-001-buprofen-stock",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": (
            "布洛芬缓释胶囊（drug_id=2）在 inventory 表共 3 个批次："
            "2000 + 15000 + 30000 = 47000 盒。"
        ),
        "golden_fact": "47000",
        "note": "单表聚合 SUM",
    },
    {
        "id": "db-003-lianhuaqingwen-sales",
        "query": "连花清瘟胶囊全年销售总额是多少？",
        "context": (
            "连花清瘟胶囊（drug_id=10）sales_records 共 2 条："
            "200000 + 1000000 = 1200000 元。"
        ),
        "golden_fact": "1200000",
        "note": "单表聚合 SUM",
    },
    {
        "id": "db-004-amoxicillin-stock",
        "query": "阿莫西林胶囊的总库存量是多少？",
        "context": (
            "阿莫西林胶囊（drug_id=1）inventory 共 3 个批次："
            "5000 + 8000 + 12000 = 25000 盒。"
        ),
        "golden_fact": "25000",
        "note": "单表聚合 SUM（换一个药品）",
    },
    {
        "id": "db-005-injection-count",
        "query": "数据库中有多少种注射剂型（注射液/注射剂）的药品？",
        "context": (
            "drugs 表中 dosage_form 含「注射」的药品有 2 种："
            "注射用头孢曲松钠、甘精胰岛素注射液。"
        ),
        "golden_fact": "2",
        "note": "条件计数 COUNT + LIKE",
    },
    # ---------- 排序取 Top-N ----------
    {
        "id": "db-006-top-sales-drug",
        "query": "全年销售额最高的药品是哪一个？",
        "context": (
            "按 sales_records.total_amount 汇总排序，连花清瘟胶囊全年 1200000 元最高。"
        ),
        "golden_fact": "连花清瘟胶囊",
        "note": "排序取 Top-1",
    },
    {
        "id": "db-007-top-stock-drug",
        "query": "总库存量最多的药品是哪一个？",
        "context": (
            "按 inventory.quantity_on_hand 汇总排序，连花清瘟胶囊 160000 盒最高。"
        ),
        "golden_fact": "连花清瘟胶囊",
        "note": "排序取 Top-1（库存维度）",
    },
    # ---------- 区域过滤 ----------
    {
        "id": "db-008-northchina-top-sales-amount",
        "query": "华北区单笔销售金额最高的记录，金额是多少？",
        "context": (
            "华北区 sales_records 中，磷酸奥司他韦胶囊(200000 元)与连花清瘟胶囊(200000 元)"
            "并列最高，单笔金额均为 200000 元。"
        ),
        "golden_fact": "200000",
        "note": "区域过滤 + 排序（数值唯一，避免并列名称歧义）",
    },
    {
        "id": "db-009-eastchina-sales-total",
        "query": "华东区全年销售总额是多少？",
        "context": (
            "华东区 sales_records.total_amount 求和 = 1032460 元。"
        ),
        "golden_fact": "1032460",
        "note": "区域过滤 + 聚合 SUM",
    },
    # ---------- 多表 JOIN ----------
    {
        "id": "db-010-oseltamivir-stock",
        "query": "磷酸奥司他韦胶囊（抗病毒药）的总库存量是多少？",
        "context": (
            "磷酸奥司他韦胶囊（drug_id=5）inventory 共 3 个批次："
            "500 + 5000 + 20000 = 25500 盒。"
        ),
        "golden_fact": "25500",
        "note": "按药品名聚合 SUM",
    },
    # ---------- 复合条件 ----------
    {
        "id": "db-011-diabetes-drug-count",
        "query": "治疗领域字段（therapeutic_area）精确等于「糖尿病」的药品一共有几种？",
        "context": (
            "drugs 中 therapeutic_area='糖尿病' 的药品有 5 种："
            "二甲双胍、格列美脲、达格列净、甘精胰岛素、阿卡波糖。"
        ),
        "golden_fact": "5",
        "note": "治疗领域精确匹配 COUNT（明确口径）",
    },
    {
        "id": "db-012-cardiovascular-drug-count",
        "query": "治疗领域字段（therapeutic_area）精确等于「心血管」的药品一共有几种？",
        "context": (
            "drugs 中 therapeutic_area 精确等于「心血管」的药品有 6 种："
            "阿托伐他汀、阿司匹林、氯吡格雷、瑞舒伐他汀、美托洛尔、依折麦布。"
        ),
        "golden_fact": "6",
        "note": "治疗领域精确匹配 COUNT（明确口径，避免广义「心血管含高血压」歧义）",
    },
    # ---------- 幻觉演示用例（用于验证裁判抓错）----------
    {
        "id": "db-002-buprofen-stock-hallucination",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "context": (
            "布洛芬缓释胶囊（drug_id=2）inventory 共 3 个批次，合计 47000 盒。"
        ),
        "golden_fact": "47000",
        "note": "幻觉演示：离线 eval 用手写错误答案 99999 验证裁判抓错",
    },
]
