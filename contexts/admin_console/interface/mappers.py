"""领域对象 → DTO（字段 snake_case，时间 Z 结尾由 DTO 处理）。"""

from __future__ import annotations

from ..domain.models import (
    AdminUserSummary,
    AnswerDetail,
    AuditLogItem,
    ConversationDetail,
    ConversationSummary,
    DocumentSummary,
    FaqItem,
    FollowUpEntry,
    LeadDetail,
    LeadSummary,
    PageResult,
    PracticeSessionSummary,
    QuestionSummary,
    RoleSummary,
)
from .question_display import (
    render_question_text,
    render_reference_answer_text,
)
from .schemas import (
    AnswerDetailOut,
    AuditLogOut,
    ConversationDetailOut,
    ConversationItemOut,
    DocumentItemOut,
    FaqItemOut,
    FollowUpEntryOut,
    LeadDetailOut,
    LeadItemOut,
    MessageOut,
    PracticeSessionItemOut,
    QuestionItemOut,
    RoleOut,
    UserItemOut,
)


def to_lead_item(model: LeadSummary) -> LeadItemOut:
    return LeadItemOut(
        lead_id=model.lead_id,
        name=model.name,
        phone_masked=model.phone_masked,
        course_id=model.course_id,
        category_id=model.category_id,
        source=model.source,
        status=model.status,
        vip_registered=model.vip_registered,
        sales_user_id=model.sales_user_id,
        last_follow_up_at=model.last_follow_up_at,
        created_at=model.created_at,
    )


def to_follow_up_entry(entry: FollowUpEntry) -> FollowUpEntryOut:
    return FollowUpEntryOut(
        follow_up_id=entry.follow_up_id,
        sales_user_id=entry.sales_user_id,
        content=entry.content,
        created_at=entry.created_at,
    )


def to_lead_detail(model: LeadDetail) -> LeadDetailOut:
    return LeadDetailOut(
        lead_id=model.lead_id,
        name=model.name,
        phone_masked=model.phone_masked,
        contact=model.contact,
        course_id=model.course_id,
        category_id=model.category_id,
        source=model.source,
        status=model.status,
        vip_registered=model.vip_registered,
        remark=model.remark,
        sales_user_id=model.sales_user_id,
        conversation_id=model.conversation_id,
        last_follow_up_at=model.last_follow_up_at,
        created_at=model.created_at,
        updated_at=model.updated_at,
        follow_up_history=[to_follow_up_entry(e) for e in model.follow_up_history],
    )


def page_payload(page: PageResult, mapper) -> dict:
    return {
        "items": [mapper(item) for item in page.items],
        "page": page.page,
        "page_size": page.page_size,
        "total": page.total,
    }


def to_conversation_item(model: ConversationSummary) -> ConversationItemOut:
    return ConversationItemOut(
        conversation_id=model.conversation_id,
        source=model.source,
        user_id=model.user_id,
        visitor_id=model.visitor_id,
        message_count=model.message_count,
        first_at=model.first_at,
        last_at=model.last_at,
    )


def to_conversation_detail(model: ConversationDetail) -> ConversationDetailOut:
    return ConversationDetailOut(
        conversation_id=model.conversation_id,
        source=model.source,
        messages=[
            MessageOut(
                message_id=m.message_id,
                role=m.role,
                message=m.message,
                course_id=m.course_id,
                source_refs=m.source_refs,
                sequence_no=m.sequence_no,
                create_time=m.create_time,
            )
            for m in model.messages
        ],
    )


def to_question_item(model: QuestionSummary) -> QuestionItemOut:
    return QuestionItemOut(
        question_id=model.question_id,
        practice_id=model.practice_id,
        video_id=model.video_id,
        chapter_id=model.chapter_id,
        question_type=model.question_type,
        status=model.status,
        full_score=model.full_score,
        created_at=model.created_at,
        sort_order=model.sort_order,
        course_id=model.course_id,
        course_title=model.course_title,
        student_id=model.student_id,
        session_type=model.session_type,
        submitted_at=model.submitted_at,
        content=model.content,
        reference_answer=model.reference_answer,
        explanation=model.explanation,
        question_text=render_question_text(model.question_type, model.content),
        reference_answer_text=render_reference_answer_text(
            model.question_type, model.reference_answer
        ),
    )


def to_document_item(model: DocumentSummary) -> DocumentItemOut:
    return DocumentItemOut(
        document_id=model.document_id,
        course_id=model.course_id,
        title=model.title,
        file_type=model.file_type,
        version=model.version,
        status=model.status,
        chunk_count=model.chunk_count,
        indexed_at=model.indexed_at,
        error_message=model.error_message,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def to_practice_session_item(model: PracticeSessionSummary) -> PracticeSessionItemOut:
    return PracticeSessionItemOut(
        practice_id=model.practice_id,
        student_id=model.student_id,
        course_id=model.course_id,
        course_title=model.course_title,
        session_type=model.session_type,
        status=model.status,
        started_at=model.started_at,
        submitted_at=model.submitted_at,
        total_score=model.total_score,
        full_score=model.full_score,
        answered_count=model.answered_count,
        correct_count=model.correct_count,
    )


def to_answer_detail(model: AnswerDetail) -> AnswerDetailOut:
    return AnswerDetailOut(
        question_id=model.question_id,
        question_type=model.question_type,
        chapter_id=model.chapter_id,
        full_score=model.full_score,
        is_correct=model.is_correct,
        score=model.score,
        grading_status=model.grading_status,
        feedback=model.feedback,
        answered_at=model.answered_at,
    )


def to_user_item(model: AdminUserSummary) -> UserItemOut:
    return UserItemOut(
        user_id=model.user_id,
        username=model.username,
        display_name=model.display_name,
        phone_masked=model.phone_masked,
        status=model.status,
        created_at=model.created_at,
        role_codes=list(model.role_codes),
    )


def to_role(model: RoleSummary) -> RoleOut:
    return RoleOut(
        role_id=model.role_id,
        role_code=model.role_code,
        role_name=model.role_name,
        permissions=list(model.permissions),
    )


def to_faq_item(model: FaqItem) -> FaqItemOut:
    return FaqItemOut(
        faq_id=model.faq_id,
        category=model.category,
        question=model.question,
        answer=model.answer,
        keywords=model.keywords,
        status=model.status,
        published_rev=model.published_rev,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def to_audit_log(model: AuditLogItem) -> AuditLogOut:
    return AuditLogOut(
        audit_id=model.audit_id,
        operator_id=model.operator_id,
        action=model.action,
        target_type=model.target_type,
        target_id=model.target_id,
        before=model.before,
        after=model.after,
        created_at=model.created_at,
        operator_name=model.operator_name,
    )
