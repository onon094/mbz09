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


# ---------- 第三轮整改 A-2 / B-6 ----------


async def test_exists_checks_database_by_conversation_and_contact(sales_session_factory):
    """A-2：exists 按“会话编号 + 联系方式”查数据库。"""
    repo = CrmLeadRepository(sales_session_factory)
    await repo.save(Lead(contact="13812345678", phone="13812345678", conversation_id="conv-1"))

    assert await repo.exists("conv-1", "13812345678") is True
    assert await repo.exists("conv-1", "13900000000") is False
    assert await repo.exists("conv-2", "13812345678") is False


async def test_save_lead_with_login_user_id(sales_session_factory):
    """B-6：登录用户留资时写入 crm_lead.user_id；匿名（未传身份）时为空。"""
    from types import SimpleNamespace

    from shared.infrastructure.db.models import SysUser

    async with sales_session_factory() as session:
        session.add(SysUser(user_id="user-1", username="user-1"))
        await session.commit()

    repo = CrmLeadRepository(sales_session_factory, SimpleNamespace(user_id="user-1"))
    lead_id = await repo.save(Lead(contact="13812345678", phone="13812345678"))

    async with sales_session_factory() as session:
        row = await session.get(CrmLead, lead_id)
        assert row.user_id == "user-1"

    # 匿名访客（没有传身份）保存的线索，user_id 为空
    anon_repo = CrmLeadRepository(sales_session_factory)
    anon_id = await anon_repo.save(Lead(contact="13900000000", phone="13900000000"))
    async with sales_session_factory() as session:
        row = await session.get(CrmLead, anon_id)
        assert row.user_id is None
