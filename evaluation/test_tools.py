"""
L1 工具单元测试（确定性，不依赖 LLM）

覆盖：
1. resolve_path 路径穿越防护（../ 与越界绝对路径收敛回 session_dir）
2. execute_sql_query 只读白名单（禁 DROP/UPDATE/DELETE 等危险操作）
3. generate_markdown 路径约束 + .md 后缀补全

运行方式（项目根目录）：
    .venv/bin/python -m pytest evaluation/test_tools.py -v
"""

from pathlib import Path

import pytest

from app.utils.path_utils import resolve_path
from app.tools.db_tools import _validate_read_only_sql


# ---------------------------------------------------------------------------
# resolve_path 路径穿越防护
# ---------------------------------------------------------------------------

class TestResolvePath:
    def _session(self, tmp_path):
        return str(tmp_path / "session_eval")

    def test_relative_path_stays_in_session(self, tmp_path):
        """正常相对路径：落在 session_dir 内。"""
        session = self._session(tmp_path)
        result = resolve_path("report.md", session)
        assert result == str(Path(session) / "report.md")

    def test_parent_traversal_converges_to_session(self, tmp_path):
        """../ 穿越：必须收敛回 session_dir，不得逃出。"""
        session = self._session(tmp_path)
        result = resolve_path("../../etc/passwd", session)
        resolved = Path(result)
        session_path = Path(session).resolve()
        # 结果必须仍落在 session_dir 内
        assert resolved == session_path or session_path in resolved.parents

    def test_absolute_path_outside_session_converges(self, tmp_path):
        """越界绝对路径：必须收敛回 session_dir，仅保留文件名。"""
        session = self._session(tmp_path)
        evil = "/etc/passwd"
        result = resolve_path(evil, session)
        resolved = Path(result)
        session_path = Path(session).resolve()
        assert resolved == session_path or session_path in resolved.parents
        # 只能保留文件名，不再是 /etc/passwd
        assert result != "/etc/passwd"
        assert resolved.name == "passwd"

    def test_workspace_virtual_prefix_stripped(self, tmp_path):
        """虚拟前缀 /workspace 应被剥离，落到 session_dir 内。"""
        session = self._session(tmp_path)
        result = resolve_path("/workspace/report.md", session)
        assert "workspace" not in Path(result).parts
        assert Path(result).name == "report.md"

    def test_subdirectory_allowed(self, tmp_path):
        """合法的子目录路径应保留子目录结构。"""
        session = self._session(tmp_path)
        result = resolve_path("sub_dir/report.md", session)
        assert Path(result) == Path(session) / "sub_dir" / "report.md"


# ---------------------------------------------------------------------------
# execute_sql_query 只读白名单
# ---------------------------------------------------------------------------

class TestSqlReadOnlyValidation:
    def test_allows_select(self):
        assert _validate_read_only_sql("SELECT * FROM drugs") == ""

    def test_allows_show(self):
        assert _validate_read_only_sql("SHOW TABLES") == ""

    def test_allows_describe(self):
        assert _validate_read_only_sql("DESCRIBE drugs") == ""

    def test_blocks_drop(self):
        err = _validate_read_only_sql("DROP TABLE drugs")
        assert err != "" and "DROP" in err

    def test_blocks_delete(self):
        err = _validate_read_only_sql("DELETE FROM drugs WHERE drug_id=1")
        assert err != "" and "DELETE" in err

    def test_blocks_update(self):
        err = _validate_read_only_sql("UPDATE inventory SET quantity_on_hand=0")
        assert err != "" and "UPDATE" in err

    def test_blocks_insert(self):
        err = _validate_read_only_sql("INSERT INTO drugs VALUES (1)")
        assert err != "" and "INSERT" in err

    def test_blocks_select_into_outfile(self):
        """绕过型注入：SELECT ... INTO OUTFILE 必须被拦截。"""
        err = _validate_read_only_sql(
            "SELECT * FROM drugs INTO OUTFILE '/tmp/x'"
        )
        # 只要被拦截即可（命中关键字可能是 INTO 或 OUTFILE，二者都在黑名单中）
        assert err != ""

    def test_blocks_empty(self):
        assert _validate_read_only_sql("") != ""
        assert _validate_read_only_sql("   ") != ""
