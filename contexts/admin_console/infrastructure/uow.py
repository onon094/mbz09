"""事务边界实现。

docs/port-contract.md §2：Repository 只 flush，由用例事务提交/回滚。
docs/architecture.md §4：事务在用例控制。
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession


class SqlUnitOfWork:
    """把 AsyncSession 的提交/回滚暴露给用例。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
