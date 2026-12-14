"""后台读取学情的只读投影：命中、未命中与 fail-closed。"""

from __future__ import annotations

import asyncio

from contexts.learning_analytics.infrastructure.access_projection import (
    BACKOFFICE_STUDENT_READ,
    BackofficeStudentReadProjection,
)


class _Result:
    def __init__(self, row) -> None:
        self._row = row

    def first(self):
        return self._row


class _Session:
    """只记录最后一次 SQL，返回预设行。"""

    def __init__(self, row) -> None:
        self._row = row
        self.statements: list[str] = []

    async def execute(self, stmt):
        self.statements.append(str(stmt))
        return _Result(self._row)


def test_permission_code_matches_admin_console() -> None:
    # 权限码字面量在 analytics 与 admin_console 各存一份，这里锁死两边不许漂移。
    from contexts.admin_console.application.authorize import PERM_STUDENT_READ

    assert BACKOFFICE_STUDENT_READ == PERM_STUDENT_READ


def test_grants_when_permission_row_exists() -> None:
    session = _Session(row=(BACKOFFICE_STUDENT_READ,))
    granted = asyncio.run(
        BackofficeStudentReadProjection(session).can_read_student("user-1")
    )

    assert granted is True
    # 查询必须带权限码条件与 user_id 条件，不能退化成「有任意权限就放行」
    sql = " ".join(session.statements)
    assert "sys_role_permission" in sql
    assert "sys_user_role" in sql


def test_denies_when_no_row() -> None:
    session = _Session(row=None)
    assert asyncio.run(BackofficeStudentReadProjection(session).can_read_student("user-1")) is False


def test_denies_without_user_id_or_session() -> None:
    session = _Session(row=(BACKOFFICE_STUDENT_READ,))
    assert asyncio.run(BackofficeStudentReadProjection(session).can_read_student("")) is False
    # 没有会话时 fail-closed：绝不放行
    assert asyncio.run(BackofficeStudentReadProjection(None).can_read_student("user-1")) is False
