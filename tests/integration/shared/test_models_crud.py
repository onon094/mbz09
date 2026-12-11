from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    ConversationMessage,
    CrmLead,
    KnowledgeDocument,
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.db.session import create_engine


async def test_ten_models_crud_defaults_and_constraints(tmp_path):
    engine = create_engine(
        Settings(_env_file=None, database_url=f"sqlite+aiosqlite:///{tmp_path/'test.db'}")
    )
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as s:
            async with transaction(s):
                user = SysUser(username="student")
                role = SysRole(role_code="student", role_name="Student")
                doc = KnowledgeDocument(
                    course_id="external", title="Title", file_path="example.md", file_type="md"
                )
                s.add_all([user, role, doc])
                await s.flush()
                s.add_all(
                    [
                        SysUserRole(user_id=user.user_id, role_id=role.role_id),
                        SysRolePermission(role_id=role.role_id, permission_code="example:read"),
                    ]
                )
                practice = PracticeSession(
                    student_id=user.user_id,
                    course_id="external",
                    course_title="Title",
                    video_ids=["video-1"],
                    session_type="practice",
                    full_score=Decimal("10.00"),
                )
                s.add(practice)
                await s.flush()
                question = PracticeQuestion(
                    practice_id=practice.practice_id,
                    question_type="essay",
                    content={"stem": "Question"},
                    reference_answer="Answer",
                    full_score=Decimal("10"),
                    sort_order=1,
                )
                s.add(question)
                await s.flush()
                answer = PracticeAnswer(
                    practice_id=practice.practice_id,
                    question_id=question.question_id,
                    student_id=user.user_id,
                    answer_content="Answer",
                )
                a, b = CrmLead(user_id=user.user_id), CrmLead()
                msg = ConversationMessage(
                    conversation_id=user.user_id,
                    user_id=user.user_id,
                    source="sales",
                    role="user",
                    message="hello",
                    sequence_no=1,
                )
                s.add_all([answer, a, b, msg])
                await s.flush()
                assert a.follow_up_history == b.follow_up_history == []
                assert a.follow_up_history is not b.follow_up_history
                assert a.vip_registered is None
                assert (
                    practice.total_score is None
                    and answer.score is None
                    and answer.is_correct is None
                )
                assert doc.chunk_count == 0 and doc.status == "pending" and doc.indexed_at is None
                assert len(user.user_id) == 36 and str(UUID(user.user_id)) == user.user_id
            async with transaction(s):
                question.status = "deprecated"
            assert await s.get(PracticeAnswer, answer.answer_id) is not None
        async with factory() as s:
            loaded = await s.scalar(select(PracticeSession))
            assert loaded.full_score == Decimal("10.00") and loaded.started_at.tzinfo is not None
            with pytest.raises(IntegrityError):
                async with transaction(s):
                    s.add(SysUser(username="student"))
            with pytest.raises(IntegrityError):
                async with transaction(s):
                    s.add(
                        PracticeSession(
                            student_id=str(UUID(int=1)),
                            course_id="x",
                            course_title="x",
                            video_ids=[],
                            session_type="practice",
                            full_score=1,
                        )
                    )
            for cls in (
                SysUser,
                SysRole,
                SysUserRole,
                SysRolePermission,
                PracticeSession,
                PracticeQuestion,
                PracticeAnswer,
                CrmLead,
                KnowledgeDocument,
                ConversationMessage,
            ):
                assert await s.scalar(select(cls)) is not None
            # 数据字典的普通 FK 不应静默级联删除用户及历史业务记录。
            with pytest.raises(IntegrityError):
                async with transaction(s):
                    await s.execute(delete(SysUser))
            # 只在本测试临时库按依赖顺序删除，验证完整 CRUD 与连接释放。
            async with transaction(s):
                for cls in (
                    PracticeAnswer,
                    PracticeQuestion,
                    PracticeSession,
                    ConversationMessage,
                    CrmLead,
                    KnowledgeDocument,
                    SysUserRole,
                    SysRolePermission,
                    SysRole,
                    SysUser,
                ):
                    await s.execute(delete(cls))
            for cls in (
                PracticeAnswer,
                PracticeQuestion,
                PracticeSession,
                ConversationMessage,
                CrmLead,
                KnowledgeDocument,
                SysUserRole,
                SysRolePermission,
                SysRole,
                SysUser,
            ):
                assert await s.scalar(select(cls)) is None
    finally:
        await engine.dispose()
