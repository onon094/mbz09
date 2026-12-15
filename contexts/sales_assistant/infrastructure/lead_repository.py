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
                        conversation_id=lead.conversation_id,  # ZG-04：线索里带上会话编号，方便后台反查对话
                        category_id=lead.category_id,
                        name=lead.name,
                        remark=lead.remark,
                        source=lead.source,
                        status="new",
                        vip_registered=lead.vip_registered,
                    )
                    session.add(orm)
                    await session.flush()  # flush 后 lead_id 由数据库默认值生成
                    return orm.lead_id
            except Exception as exc:
                last_error = exc
                logger.warning("lead_save_failed attempt=%s", attempt + 1)
        raise last_error  # 重试后仍失败，抛出去让上层处理

    async def update_vip_status(self, lead_id: str, registered: bool) -> None:
        """把 VIP 上报结果写回 crm_lead.vip_registered。

        上报是「尽力而为」：失败不抛异常、不覆盖线索本身，只把标记置 False，
        让负责老师能从后台看到「这条线索还没进 VIP 流程」。
        """
        try:
            async with self.session_factory() as session, transaction(session):
                orm = await session.get(CrmLead, lead_id)
                if orm is not None:
                    orm.vip_registered = registered
        except Exception:
            logger.warning("lead_vip_status_update_failed")
