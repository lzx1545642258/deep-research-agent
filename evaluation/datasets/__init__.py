"""评测数据集聚合：db / web / ragflow / report 四类统一对外。"""

from evaluation.datasets.db_cases import DB_CASES
from evaluation.datasets.ragflow_cases import RAGFLOW_CASES
from evaluation.datasets.report_cases import REPORT_CASES
from evaluation.datasets.web_cases import WEB_CASES

ALL_CASES = DB_CASES + WEB_CASES + RAGFLOW_CASES + REPORT_CASES

CATEGORIES = ("db", "web", "ragflow", "report")


def cases_by_category(category: str | None = None) -> list[dict]:
    """按类别取用例；category=None 返回全部。"""
    if category is None:
        return ALL_CASES
    return [c for c in ALL_CASES if c.get("category") == category]


__all__ = [
    "ALL_CASES",
    "CATEGORIES",
    "DB_CASES",
    "RAGFLOW_CASES",
    "REPORT_CASES",
    "WEB_CASES",
    "cases_by_category",
]
