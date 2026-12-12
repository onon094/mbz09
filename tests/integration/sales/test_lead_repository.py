"""测试：CrmLeadRepository 写入线索。"""

from contexts.sales_assistant.domain.ports import Lead
from contexts.sales_assistant.infrastructure.lead_repository import CrmLeadRepository
from shared.infrastructure.db.models import CrmLead


async def test_save_phone_lead(sales_session_factory):
    """保存一条手机号线索，能从库里读回正确字段。"""
    repo = CrmLeadRepository(sales_session_factory)
    lead_id = await repo.save(
        Lead(contact="13812345678", phone="13812345678", category_id="be_java", remark="想学后端")
    )
    assert lead_id

    async with sales_session_factory() as session:
        row = await session.get(CrmLead, lead_id)
        assert row is not None
        assert row.phone == "13812345678"
        assert row.contact == "13812345678"
        assert row.category_id == "be_java"
        assert row.remark == "想学后端"
        assert row.source == "sales"
        assert row.status == "new"


async def test_save_wechat_lead(sales_session_factory):
    """微信留资：微信存进 contact，phone 为空。"""
    repo = CrmLeadRepository(sales_session_factory)
    lead_id = await repo.save(Lead(contact="zhangsan2024", wechat="zhangsan2024"))

    async with sales_session_factory() as session:
        row = await session.get(CrmLead, lead_id)
        assert row.contact == "zhangsan2024"
        assert row.phone is None


async def test_save_lead_with_name(sales_session_factory):
    """带姓氏的线索，姓氏存进 name。"""
    repo = CrmLeadRepository(sales_session_factory)
    lead_id = await repo.save(Lead(contact="13812345678", phone="13812345678", name="张"))

    async with sales_session_factory() as session:
        row = await session.get(CrmLead, lead_id)
        assert row.name == "张"
