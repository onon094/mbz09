"""直接从用户 v0.6 数据字典读取列约束，防止 ORM 私自增减字段。"""

import re
from pathlib import Path

from sqlalchemy import JSON, Boolean, Integer, Numeric, String, Text
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

from shared.infrastructure.db import Base
from shared.infrastructure.db.types import UTCDateTime


def dictionary():
    text = Path("docs/数据库设计_v0.6.md").read_text(encoding="utf-8")
    result = {}
    for name, body in re.findall(r"#### (\w+) —[^\n]*\n(.*?)(?=\n###|\n## |\Z)", text, re.S):
        fields = {}
        for field, kind, rules in re.findall(r"^\| (\w+) \| ([^|]+) \| ([^|]+) \|", body, re.M):
            if field not in {"字段"}:
                fields[field] = (kind.strip(), rules.strip())
        result[name] = fields
    return result


#: v0.6 数据字典之后新增的表（由独立测试约束，不参与 98 列基线对照）
#: - sales_faq：后台 FAQ 管理（v0.7）
#: - llm_token_usage：LLM 用量明细，后台「token 用量」的数据源（v0.6 补充，迁移 0004）
#: - practice_quota_reset：后台重置学员每日练习/考试次数的标记（迁移 0005）
POST_V06_TABLES = {"sales_faq", "llm_token_usage", "practice_quota_reset"}


def test_all_98_columns_match_dictionary():
    expected = dictionary()
    assert len(expected) == 11
    # 字典是 v0.6 的 11 张核心表；后续新增表不改变既有列基线，避免字典被无声改写。
    assert set(Base.metadata.tables) - POST_V06_TABLES == set(expected)
    v06_tables = [t for n, t in Base.metadata.tables.items() if n not in POST_V06_TABLES]
    assert sum(len(t.columns) for t in v06_tables) == 98
    for name, fields in expected.items():
        table = Base.metadata.tables[name]
        assert set(table.columns.keys()) == set(fields), name
        for field, (kind, rules) in fields.items():
            column = table.c[field]
            assert column.nullable == ("NULL" in rules.split()), (name, field)
            assert column.primary_key == ("PK" in rules.split())
            if "FK" in rules.split():
                target = rules.split("FK ")[1].split()[0]
                assert {f.column.table.name for f in column.foreign_keys} == {target}
            else:
                assert not column.foreign_keys
            if kind in {"ID", "EXT"} or kind.startswith("VARCHAR"):
                length = {"ID": 36, "EXT": 128}.get(kind)
                if length is None:
                    length = int(re.search(r"\d+", kind)[0])
                assert isinstance(column.type, String) and column.type.length == length
            elif kind == "DT":
                assert isinstance(column.type, UTCDateTime)
            elif kind == "BOOL":
                assert isinstance(column.type, Boolean)
            elif kind == "JSON":
                assert isinstance(column.type, JSON) and column.type.none_as_null
            elif kind == "TEXT":
                assert isinstance(column.type, Text)
            elif kind == "INT":
                assert isinstance(column.type, Integer)
            elif kind.startswith("DECIMAL"):
                assert isinstance(column.type, Numeric)
                assert (column.type.precision, column.type.scale) == (8, 2)
            if rules not in {"PK", "NN"} and not any(
                x in rules for x in ("NULL", "FK", "UQ", "PK")
            ):
                assert column.default is not None
                if rules == "[]":
                    assert column.default.arg(None) == []
                    assert column.default.arg(None) is not column.default.arg(None)
                elif rules.isdigit():
                    assert column.default.arg == int(rules)
                else:
                    assert column.default.arg == rules


def test_mysql_ddl_and_unique_indexes():
    for table in Base.metadata.sorted_tables:
        assert str(CreateTable(table).compile(dialect=mysql.dialect()))
        for index in table.indexes:
            assert str(CreateIndex(index).compile(dialect=mysql.dialect()))
    expected_unique = {
        "conversation_message": {("conversation_id", "sequence_no")},
        "practice_question": {("practice_id", "sort_order")},
        "practice_answer": {("practice_id", "question_id", "student_id")},
        "sys_user": {("external_user_id",), ("username",)},
        "sys_role": {("role_code",)},
    }
    from sqlalchemy import UniqueConstraint

    for name, expected in expected_unique.items():
        actual = {
            tuple(c.name for c in u.columns)
            for u in Base.metadata.tables[name].constraints
            if isinstance(u, UniqueConstraint)
        }
        assert actual == expected
    assert list(Base.metadata.tables["sys_user_role"].primary_key.columns.keys()) == [
        "user_id",
        "role_id",
    ]
    assert list(Base.metadata.tables["sys_role_permission"].primary_key.columns.keys()) == [
        "role_id",
        "permission_code",
    ]


def test_required_indexes_exactly_match_v06():
    expected = {
        "operation_log": {("operator_id", "created_at"), ("target_type", "target_id")},
        "practice_session": {("student_id", "session_type", "started_at")},
        "crm_lead": {("status", "created_at"), ("sales_user_id", "last_follow_up_at")},
        "knowledge_document": {("course_id", "status"), ("course_id", "file_hash")},
        "conversation_message": {
            ("user_id", "source", "create_time"),
            ("visitor_id", "source", "create_time"),
        },
        "sales_faq": {("category", "status")},
        "llm_token_usage": {("created_at",), ("source", "created_at")},
    }
    for name, table in Base.metadata.tables.items():
        assert {tuple(c.name for c in index.columns) for index in table.indexes} == expected.get(
            name, set()
        )


def test_llm_token_usage_table_shape():
    """用量表只存计数与归属，不存 prompt / 补全正文。"""
    table = Base.metadata.tables["llm_token_usage"]
    assert set(table.columns.keys()) == {
        "usage_id",
        "model",
        "source",
        "kind",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "created_at",
    }
    assert list(table.primary_key.columns.keys()) == ["usage_id"]
    for name in ("prompt_tokens", "completion_tokens", "total_tokens"):
        assert isinstance(table.c[name].type, Integer)
        assert table.c[name].nullable is False
    assert isinstance(table.c["created_at"].type, UTCDateTime)
    # 统计表不挂外键：模型调用可能发生在没有用户会话的后台任务里
    assert not any(column.foreign_keys for column in table.columns)


def test_sales_faq_table_shape():
    """v0.7 新增：sales_faq 只承载 FAQ 词条，不复制业务表职责。"""
    table = Base.metadata.tables["sales_faq"]
    assert set(table.columns.keys()) == {
        "faq_id",
        "category",
        "question",
        "answer",
        "keywords",
        "status",
        "published_rev",
        "created_at",
        "updated_at",
    }
    assert table.c.faq_id.primary_key
    assert table.c.faq_id.type.length == 32
    assert isinstance(table.c.answer.type, Text)
    assert isinstance(table.c.created_at.type, UTCDateTime)


def test_practice_quota_reset_table_shape():
    """重置表只保存限额标记，不复制 practice 业务记录。"""
    table = Base.metadata.tables["practice_quota_reset"]
    assert set(table.columns.keys()) == {
        "student_id",
        "session_type",
        "quota_date",
        "reset_at",
    }
    assert list(table.primary_key.columns.keys()) == [
        "student_id",
        "session_type",
        "quota_date",
    ]
    assert table.c.student_id.type.length == 36
    assert table.c.session_type.type.length == 20
    assert table.c.quota_date.type.length == 10
    assert isinstance(table.c.reset_at.type, UTCDateTime)
    assert {fk.column.table.name for fk in table.c.student_id.foreign_keys} == {"sys_user"}
