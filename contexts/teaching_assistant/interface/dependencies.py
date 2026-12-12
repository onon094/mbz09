"""智能助教接口层依赖装配（仅依赖 shared.infrastructure.web.dependencies，不导入 api）。"""

from fastapi import Depends, Request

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
from shared.infrastructure.web.dependencies import (
    cache_dependency,
    get_conversation_store,
    get_course_http_client,
    get_llm,
    get_settings_dependency,
    get_vectorstore,
)


def get_teaching_config(
    settings=Depends(get_settings_dependency),  # noqa: B008
) -> TeachingConfig:
    return TeachingConfig.from_settings(settings)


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


def _get_embedding(config: TeachingConfig, settings) -> OpenAICompatibleEmbeddingAdapter:
    api_key = config.embedding_api_key or settings.llm_api_key.get_secret_value()
    base_url = config.embedding_base_url or settings.llm_base_url
    return OpenAICompatibleEmbeddingAdapter(
        api_key=api_key,
        base_url=base_url,
        model=config.embedding_model,
        dimensions=config.embedding_dim,
        timeout=config.embedding_timeout,
    )


def _get_vector_store(config: TeachingConfig, vectorstore) -> MilvusChunkStore:
    return MilvusChunkStore(
        vectorstore,
        collection_name=config.collection_name,
        embedding_dim=config.embedding_dim,
    )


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
    cache=Depends(cache_dependency("teaching")),  # noqa: B008
) -> AskService:
    doc_repo = _get_doc_repo(request)
    content_store = _get_content_store(config)
    return AskService(
        course_permission=MbzCoursePermissionAdapter(
            course_http=course_http,
            course_api_base_url=settings.course_api_base_url,
            dev_allowed_courses=config.dev_allowed_courses,
        ),
        llm=SharedLLMAdapter(llm_client),
        embedding=_get_embedding(config, settings),
        rerank=HttpRerankAdapter(
            api_key=config.rerank_api_key,
            base_url=config.rerank_base_url,
            model=config.rerank_model,
            timeout=config.rerank_timeout,
        ),
        vector_store=_get_vector_store(config, vectorstore),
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
            embedding=_get_embedding(config, settings),
            vector_store=_get_vector_store(config, vectorstore),
            max_chunk_chars=config.max_chunk_chars,
            overlap_chars=config.overlap_chars,
        )
        request.app.state.teaching_kb_service = cached
    return cached
