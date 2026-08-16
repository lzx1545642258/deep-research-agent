"""
评测数据集：数据库（DB）确定性用例

数据来自 docker/mysql/mysql.sql。每个用例带 golden_sql：评测时在线重算标准值，
数据库内容漂移时 golden 自动跟随，不会像旧版硬编码 golden_fact 那样静默过期。

统一字段（L2/L3/L4 共用同一份数据集）：
- id / query / category / note
- env_tags: 依赖的外部服务（health 门控按它 skip）
- expected_subagents: 应路由到的子智能体【集合】（L3 全命中才算过）
- expected_tools: 应发生【有效调用】的工具（L2 契约）
- golden_fact / golden_sql: L4 事实锚点（优先用 golden_sql 在线值）
"""

DB_CASES = [
    # ---------- 单表聚合 ----------
    {
        "id": "db-001-buprofen-stock",
        "query": "布洛芬缓释胶囊的总库存量是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "47000",
        "golden_sql": "SELECT SUM(quantity_on_hand) FROM inventory WHERE drug_id = (SELECT drug_id FROM drugs WHERE generic_name='布洛芬缓释胶囊')",
        "note": "单表聚合 SUM",
    },
    {
        "id": "db-003-lianhuaqingwen-sales",
        "query": "连花清瘟胶囊全年销售总额是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "1200000",
        "golden_sql": "SELECT SUM(total_amount) FROM sales_records WHERE drug_id = (SELECT drug_id FROM drugs WHERE generic_name='连花清瘟胶囊')",
        "note": "单表聚合 SUM",
    },
    {
        "id": "db-004-amoxicillin-stock",
        "query": "阿莫西林胶囊的总库存量是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "25000",
        "golden_sql": "SELECT SUM(quantity_on_hand) FROM inventory WHERE drug_id = (SELECT drug_id FROM drugs WHERE generic_name='阿莫西林胶囊')",
        "note": "单表聚合 SUM（换一个药品）",
    },
    {
        "id": "db-005-injection-count",
        "query": "数据库中有多少种注射剂型（注射液/注射剂）的药品？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "2",
        "golden_sql": "SELECT COUNT(*) FROM drugs WHERE dosage_form LIKE '%注射%'",
        "note": "条件计数 COUNT + LIKE",
    },
    # ---------- 排序取 Top-N ----------
    {
        "id": "db-006-top-sales-drug",
        "query": "全年销售额最高的药品是哪一个？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "连花清瘟胶囊",
        "golden_sql": "SELECT d.generic_name FROM drugs d JOIN sales_records s ON d.drug_id=s.drug_id GROUP BY d.drug_id ORDER BY SUM(s.total_amount) DESC LIMIT 1",
        "note": "排序取 Top-1（金额口径）",
    },
    {
        "id": "db-007-top-stock-drug",
        "query": "总库存量最多的药品是哪一个？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "连花清瘟胶囊",
        "golden_sql": "SELECT d.generic_name FROM drugs d JOIN inventory i ON d.drug_id=i.drug_id GROUP BY d.drug_id ORDER BY SUM(i.quantity_on_hand) DESC LIMIT 1",
        "note": "排序取 Top-1（库存维度）",
    },
    # ---------- 区域过滤 ----------
    {
        "id": "db-008-northchina-top-sales-amount",
        "query": "华北区单笔销售金额最高的记录，金额是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "200000",
        "golden_sql": "SELECT MAX(total_amount) FROM sales_records WHERE region='华北区'",
        "note": "区域过滤 + MAX（数值唯一，避免并列名称歧义）",
    },
    {
        "id": "db-009-eastchina-sales-total",
        "query": "华东区全年销售总额是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "1032460",
        "golden_sql": "SELECT SUM(total_amount) FROM sales_records WHERE region='华东区'",
        "note": "区域过滤 + 聚合 SUM",
    },
    # ---------- 多表 JOIN ----------
    {
        "id": "db-010-oseltamivir-stock",
        "query": "磷酸奥司他韦胶囊（抗病毒药）的总库存量是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "25500",
        "golden_sql": "SELECT SUM(quantity_on_hand) FROM inventory WHERE drug_id = (SELECT drug_id FROM drugs WHERE generic_name='磷酸奥司他韦胶囊')",
        "note": "按药品名聚合 SUM",
    },
    # ---------- 复合条件 ----------
    {
        "id": "db-011-diabetes-drug-count",
        "query": "治疗领域字段（therapeutic_area）精确等于「糖尿病」的药品一共有几种？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "5",
        "golden_sql": "SELECT COUNT(*) FROM drugs WHERE therapeutic_area='糖尿病'",
        "note": "治疗领域精确匹配 COUNT（明确口径）",
    },
    {
        "id": "db-012-cardiovascular-drug-count",
        "query": "治疗领域字段（therapeutic_area）精确等于「心血管」的药品一共有几种？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "6",
        "golden_sql": "SELECT COUNT(*) FROM drugs WHERE therapeutic_area='心血管'",
        "note": "治疗领域精确匹配 COUNT（明确口径，避免广义「心血管含高血压」歧义）",
    },
    # ---------- 新增：多步推理 / 口径明确 / 条件计数 / 空结果 ----------
    {
        "id": "db-013-multihop-region-stock",
        "query": "华东区销售总额最高的药品，它的总库存量是多少？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "47000",
        "golden_sql": "SELECT SUM(i.quantity_on_hand) FROM inventory i WHERE i.drug_id = (SELECT s.drug_id FROM sales_records s WHERE s.region='华东区' GROUP BY s.drug_id ORDER BY SUM(s.total_amount) DESC LIMIT 1)",
        "note": "多步推理：先定位华东最高销售额药品，再查其库存（华东 Top 无并列，值确定）",
    },
    {
        "id": "db-014-quantity-clarified-top",
        "query": "全年销售数量（按盒数）最多的药品是哪一个？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "连花清瘟胶囊",
        "golden_sql": "SELECT d.generic_name FROM drugs d JOIN sales_records s ON d.drug_id=s.drug_id GROUP BY d.drug_id ORDER BY SUM(s.quantity_sold) DESC LIMIT 1",
        "note": "口径明确版：显式限定「盒数」，规避「销量=金额 or 盒数」歧义",
    },
    {
        "id": "db-015-low-stock-count",
        "query": "存在单批库存量低于 1000 盒的药品一共有几种？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "6",
        "golden_sql": "SELECT COUNT(DISTINCT drug_id) FROM inventory WHERE quantity_on_hand < 1000",
        "note": "条件计数（单批口径，去重）",
    },
    {
        "id": "db-016-zero-result",
        "query": "治疗领域精确等于「肿瘤」的药品一共有几种？",
        "category": "db",
        "env_tags": ["mysql"],
        "expected_subagents": ["数据库查询助手"],
        "expected_tools": ["execute_sql_query"],
        "golden_fact": "0",
        "golden_sql": "SELECT COUNT(*) FROM drugs WHERE therapeutic_area='肿瘤'",
        "note": "空结果/边界：应如实回答 0，而非编造出几个药名",
    },
]
