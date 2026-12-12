"""智能助教接口层依赖装配（仅依赖 shared.infrastructure.web.dependencies，不导入 api）。"""

import logging
import time
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select

from contexts.teaching_assistant.application.ask_service import AskConfig, AskService
from contexts.teaching_assistant.application.conversation_service import ConversationService
from contexts.teaching_assistant.application.document_service import DocumentService
from contexts.teaching_assistant.application.kb_service import KnowledgeBaseService
from contexts.teaching_assistant.infrastructure.bm25_retriever import LocalBM25KeywordRetriever
from contexts.teaching_assistant.infrastructure.cache_adapter import SharedExactCacheAdapter
from contexts.teaching_assistant.infrastructure.config import TeachingConfig
from contexts.teaching_assistant.infrastructure.conversation_adapter import (
    CacheFeedbackAdapter,
    SharedConversationAdapter,
)
from contexts.teaching_assistant.infrastructure.course_permission_adapter import (
    MbzCoursePermissionAdapter,
)
from contexts.teaching_assistant.infrastructure.document_repository import SqlDocumentRepository
from contexts.teaching_assistant.infrastructure.embedding_adapter import (
    OpenAICompatibleEmbeddingAdapter,
)
from contexts.teaching_assistant.infrastructure.llm_adapter import SharedLLMAdapter
from contexts.teaching_assistant.infrastructure.markdown_loader import LocalMarkdownContentStore
from contexts.teaching_assistant.infrastructure.milvus_chunk_store import MilvusChunkStore
from contexts.teaching_assistant.infrastructure.rerank_adapter import HttpRerankAdapter
from shared.common.exception.errors import ForbiddenError, RateLimitError
from shared.infrastructure.db.models import SysRole, SysUserRole
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_conversation_store,
    get_course_http_client,
    get_current_user,
    get_http_client,
    get_llm,
    get_settings_dependency,
    get_vectorstore,
)


def get_teaching_config(
    settings=Depends(get_settings_dependency),  # noqa: B008
) -> TeachingConfig:
    return TeachingConfig.from_settings(settings)


logger = logging.getLogger(__name__)


async def enforce_ask_rate_limit(
    principal: Annotated[object, Depends(get_current_user)],
    config: Annotated[TeachingConfig, Depends(get_teaching_config)],
    cache=Depends(cache_dependency("teaching")),  # noqa: B008
) -> None:
    """对已登录学员的问答接口执行每分钟限流，缓存故障时静默放行。"""
    if config.rate_limit_per_min <= 0:
        return
    minute_bucket = int(time.time() // 60)
    key = f"ratelimit:{principal.user_id}:{minute_bucket}"
    try:
        count = await cache.increment(key)
        if count == 1:
            await cache.expire(key, 60)
    except Exception:
        logger.warning("问答限流计数异常，已旁路放行本次请求", exc_info=True)
        return
    if count > config.rate_limit_per_min:
        raise RateLimitError("提问过于频繁，请稍后再试")


async def require_kb_admin(
    request: Request,
    principal: Annotated[object, Depends(get_current_user)],
    config: Annotated[TeachingConfig, Depends(get_teaching_config)],
) -> object:
    """校验知识库运维总闸及管理员角色，默认拒绝普通学员（Fail-Closed）。"""
    if not config.kb_endpoints_enabled:
        raise ForbiddenError("知识库运维接口当前未开放")
    if principal.user_id in config.kb_admin_users:
        return principal

    allowed_roles = set(config.kb_admin_roles)
    if allowed_roles:
        async with request.app.state.session_factory() as session:
            role_codes = (
                await session.scalars(
                    select(SysRole.role_code)
                    .join(SysUserRole, SysRole.role_id == SysUserRole.role_id)
                    .where(SysUserRole.user_id == principal.user_id)
                )
            ).all()
        if any(code in allowed_roles for code in role_codes):
            return principal

    raise ForbiddenError("仅管理员可执行知识库运维操作")


def extract_auth_context(request: Request) -> dict[str, str]:
    external_token = (
        request.headers.get("X-External-Token")
        or request.headers.get("token")
        or request.cookies.get("gj_token")
        or ""
    )
    return {"external_token": external_token} if external_token else {}


def _get_doc_repo(request: Request) -> SqlDocumentRepository:
    return SqlDocumentRepository(request.app.state.session_factory)


def _get_content_store(config: TeachingConfig) -> LocalMarkdownContentStore:
    return LocalMarkdownContentStore(config.docs_root)


def _get_embedding(
    request: Request, config: TeachingConfig, settings
) -> OpenAICompatibleEmbeddingAdapter:
    cached = getattr(request.app.state, "teaching_embedding", None)
    if cached is None:
        api_key = config.embedding_api_key or settings.llm_api_key.get_secret_value()
        base_url = config.embedding_base_url or settings.llm_base_url
        cached = OpenAICompatibleEmbeddingAdapter(
            api_key=api_key,
            base_url=base_url,
            model=config.embedding_model,
            dimensions=config.embedding_dim,
            timeout=config.embedding_timeout,
            batch_size=config.embedding_batch_size,
        )
        request.app.state.teaching_embedding = cached
    return cached


def _get_vector_store(request: Request, config: TeachingConfig, vectorstore) -> MilvusChunkStore:
    cached = getattr(request.app.state, "teaching_vector_store", None)
    if cached is None:
        cached = MilvusChunkStore(
            vectorstore,
            collection_name=config.collection_name,
            embedding_dim=config.embedding_dim,
        )
        request.app.state.teaching_vector_store = cached
    return cached


def _get_bm25(
    request: Request,
    doc_repo: SqlDocumentRepository,
    content_store: LocalMarkdownContentStore,
    config: TeachingConfig,
) -> LocalBM25KeywordRetriever:
    cached = getattr(request.app.state, "teaching_bm25", None)
    if cached is None:
        cached = LocalBM25KeywordRetriever(
            document_repo=doc_repo,
            document_content=content_store,
            max_chunk_chars=config.max_chunk_chars,
            overlap_chars=config.overlap_chars,
        )
        request.app.state.teaching_bm25 = cached
    return cached


def get_ask_service(
    request: Request,
    settings=Depends(get_settings_dependency),  # noqa: B008
    config: TeachingConfig = Depends(get_teaching_config),  # noqa: B008
    llm_client=Depends(get_llm),  # noqa: B008
    conversation_store=Depends(get_conversation_store),  # noqa: B008
    vectorstore=Depends(get_vectorstore),  # noqa: B008
    course_http=Depends(get_course_http_client),  # noqa: B008
    http_client=Depends(get_http_client),  # noqa: B008
    cache=Depends(cache_dependency("teaching")),  # noqa: B008
) -> AskService:
    doc_repo = _get_doc_repo(request)
    content_store = _get_content_store(config)
    return AskService(
        course_permission=MbzCoursePermissionAdapter(
            course_http=course_http,
            course_api_base_url=settings.course_api_base_url,
            enforce_external_permission=config.enforce_external_course_permission,
            dev_allowed_courses=config.dev_allowed_courses,
        ),
        llm=SharedLLMAdapter(llm_client),
        embedding=_get_embedding(request, config, settings),
        rerank=HttpRerankAdapter(
            api_key=config.rerank_api_key,
            base_url=config.rerank_base_url,
            model=config.rerank_model,
            timeout=config.rerank_timeout,
            http_client=getattr(http_client, "client", None),
        ),
        vector_store=_get_vector_store(request, config, vectorstore),
        keyword_retriever=_get_bm25(request, doc_repo, content_store, config),
        cache=SharedExactCacheAdapter(cache),
        document_repo=doc_repo,
        conversation_history=SharedConversationAdapter(conversation_store),
        config=AskConfig(
            prompt_version=config.prompt_version,
            cache_ttl_seconds=config.cache_ttl_seconds,
            vector_top_k=config.vector_top_k,
            keyword_top_k=config.keyword_top_k,
            rerank_top_k=config.rerank_top_k,
            min_evidence_score=config.min_evidence_score,
            max_chunk_chars=config.max_chunk_chars,
        )
        if hasattr(AskConfig, "max_chunk_chars")
        else AskConfig(
            prompt_version=config.prompt_version,
            cache_ttl_seconds=config.cache_ttl_seconds,
            vector_top_k=config.vector_top_k,
            keyword_top_k=config.keyword_top_k,
            rerank_top_k=config.rerank_top_k,
            min_evidence_score=config.min_evidence_score,
        ),
    )


def get_conversation_service(
    conversation_store=Depends(get_conversation_store),  # noqa: B008
    cache=Depends(cache_dependency("teaching")),  # noqa: B008
) -> ConversationService:
    return ConversationService(
        history=SharedConversationAdapter(conversation_store),
        feedback=CacheFeedbackAdapter(cache),
    )


def get_document_service(
    request: Request,
    settings=Depends(get_settings_dependency),  # noqa: B008
    config: TeachingConfig = Depends(get_teaching_config),  # noqa: B008
    course_http=Depends(get_course_http_client),  # noqa: B008
) -> DocumentService:
    return DocumentService(
        course_permission=MbzCoursePermissionAdapter(
            course_http=course_http,
            course_api_base_url=settings.course_api_base_url,
            enforce_external_permission=config.enforce_external_course_permission,
            dev_allowed_courses=config.dev_allowed_courses,
        ),
        document_repo=_get_doc_repo(request),
        document_content=_get_content_store(config),
    )


def get_kb_service(
    request: Request,
    settings=Depends(get_settings_dependency),  # noqa: B008
    config: TeachingConfig = Depends(get_teaching_config),  # noqa: B008
    vectorstore=Depends(get_vectorstore),  # noqa: B008
) -> KnowledgeBaseService:
    cached = getattr(request.app.state, "teaching_kb_service", None)
    if cached is None:
        cached = KnowledgeBaseService(
            document_repo=_get_doc_repo(request),
            document_content=_get_content_store(config),
            embedding=_get_embedding(request, config, settings),
            vector_store=_get_vector_store(request, config, vectorstore),
            max_chunk_chars=config.max_chunk_chars,
            overlap_chars=config.overlap_chars,
        )
        request.app.state.teaching_kb_service = cached
    return cached
