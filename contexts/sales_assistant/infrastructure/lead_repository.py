"""线索仓储：把 Lead（领域对象）写入 crm_lead 表。"""

import logging

from sqlalchemy import or_, select

from contexts.sales_assistant.domain.ports import Lead
from shared.infrastructure.db import transaction
from shared.infrastructure.db.models import CrmLead

logger = logging.getLogger(__name__)


class CrmLeadRepository:
    """把线索写进 crm_lead；每次 save 自己开事务，返回线索 id。"""

    def __init__(self, session_factory, identity=None) -> None:
        self.session_factory = session_factory
        # B-6：登录用户留资时，把账号 id 一并写进 crm_lead.user_id；匿名访客为 None。
        self._user_id = getattr(identity, "user_id", None) if identity is not None else None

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
                        # B-6：登录用户留资时关联账号；匿名访客这里是 None
                        user_id=self._user_id,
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

    async def exists(self, conversation_id: str, contact: str) -> bool:
        """查数据库：这个会话里是不是已经存过这个联系方式（A-2 去重以数据库为准）。"""
        if not conversation_id or not contact:
            return False
        async with self.session_factory() as session:
            found = await session.scalar(
                select(CrmLead.lead_id)
                .where(
                    CrmLead.conversation_id == conversation_id,
                    or_(CrmLead.phone == contact, CrmLead.contact == contact),
                )
                .limit(1)
            )
        return found is not None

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
