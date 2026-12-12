"""线索仓储：把 Lead（领域对象）写入 crm_lead 表。"""

import logging

from contexts.sales_assistant.domain.ports import Lead
from shared.infrastructure.db import transaction
from shared.infrastructure.db.models import CrmLead

logger = logging.getLogger(__name__)


class CrmLeadRepository:
    """把线索写进 crm_lead；每次 save 自己开事务，返回线索 id。"""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def save(self, lead: Lead) -> str:
        """把一条线索落库，返回生成的 lead_id。

        说明：电话存 phone、微信存 contact（contact 统一存“联系方式”原文），
        意向方向存 category_id（二级岗位 id），姓氏存 name，来源固定 sales，状态默认 new。

        写入失败会重试一次（数据库偶发锁/连接问题）；仍失败就抛异常，交给上层友好提示。
        """
        last_error = None
        for attempt in range(2):  # 第一次 + 重试一次
            try:
                async with self.session_factory() as session, transaction(session):
                    orm = CrmLead(
                        phone=lead.phone,
                        contact=lead.contact,
                        category_id=lead.category_id,
                        name=lead.name,
                        remark=lead.remark,
                        source=lead.source,
                        status="new",
                    )
                    session.add(orm)
                    await session.flush()  # flush 后 lead_id 由数据库默认值生成
                    return orm.lead_id
            except Exception as exc:
                last_error = exc
                logger.warning("lead_save_failed attempt=%s", attempt + 1)
        raise last_error  # 重试后仍失败，抛出去让上层处理
