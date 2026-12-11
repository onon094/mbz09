"""线索仓储：把 Lead（领域对象）写入 crm_lead 表。"""

from contexts.sales_assistant.domain.ports import Lead
from shared.infrastructure.db import transaction
from shared.infrastructure.db.models import CrmLead


class CrmLeadRepository:
    """把线索写进 crm_lead；每次 save 自己开事务，返回线索 id。"""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def save(self, lead: Lead) -> str:
        """把一条线索落库，返回生成的 lead_id。

        说明：电话存 phone、微信存 contact（contact 统一存“联系方式”原文），
        意向方向存 category_id（二级岗位 id），来源固定 sales，状态默认 new。
        """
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
