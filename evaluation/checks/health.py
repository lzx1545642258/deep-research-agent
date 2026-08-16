"""
环境门控：MySQL / Tavily / RAGFlow 探活

评测用例通过 env_tags 声明依赖（如 ["mysql"]、["ragflow"]）；
服务不可用时该品类用例 pytest.skip 而不是硬挂——
这正是旧体系中 RAGFlow 用例「从来没被跑过」的隐形原因之一。

探活结果进程内缓存，避免每条用例重复探测。
"""

from __future__ import annotations

import os
import socket
from functools import lru_cache

import pytest
import requests
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())


@lru_cache
def mysql_ok() -> bool:
    try:
        from mysql.connector import connect

        from app.tools.db_tools import get_db_config

        config = {**get_db_config(), "connection_timeout": 5}
        with connect(**config):
            return True
    except Exception:
        return False


@lru_cache
def tavily_ok() -> bool:
    """不消耗搜索额度：只校验 key 存在且 api.tavily.com:443 可达。"""
    if not os.getenv("TAVILY_API_KEY"):
        return False
    try:
        with socket.create_connection(("api.tavily.com", 443), timeout=5):
            return True
    except OSError:
        return False


@lru_cache
def ragflow_ok() -> bool:
    base = os.getenv("RAGFLOW_API_URL", "").rstrip("/")
    key = os.getenv("RAGFLOW_API_KEY")
    if not base or not key:
        return False
    try:
        resp = requests.get(
            f"{base}/api/v1/chats",
            headers={"Authorization": f"Bearer {key}"},
            timeout=5,
        )
        return resp.status_code == 200
    except Exception:
        return False


_CHECKERS = {"mysql": mysql_ok, "tavily": tavily_ok, "ragflow": ragflow_ok}


def unavailable_services(env_tags: list[str]) -> list[str]:
    """返回用例依赖中当前不可用的服务列表（空列表 = 全部就绪）。"""
    return [t for t in env_tags if t in _CHECKERS and not _CHECKERS[t]()]


def skip_if_unavailable(env_tags: list[str]) -> None:
    """pytest 用：依赖服务不可用时跳过该用例。"""
    missing = unavailable_services(env_tags)
    if missing:
        pytest.skip(f"依赖服务不可用，跳过：{', '.join(missing)}")
