"""助教模块私有配置（复用 shared Settings，并补充未合入公共层的模块环境变量）。"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class TeachingConfig:
    docs_root: str = "uploads/teaching/docs"
    pdfs_root: str = "uploads/teaching/PDF"
    collection_name: str = "teaching_assistant_chunks"
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model: str = ""
    embedding_dim: int = 1024
    embedding_timeout: float = 30.0
    rerank_api_key: str = ""
    rerank_base_url: str = ""
    rerank_model: str = ""
    rerank_timeout: float = 15.0
    prompt_version: str = "v1"
    cache_ttl_seconds: int = 7 * 24 * 3600
    min_evidence_score: float = 0.45
    vector_top_k: int = 12
    keyword_top_k: int = 12
    rerank_top_k: int = 5
    max_chunk_chars: int = 700
    overlap_chars: int = 80
    dev_allowed_courses: tuple[str, ...] = ()

    @classmethod
    def from_settings(cls, settings: object | None = None) -> "TeachingConfig":
        def _env(name: str, default: str = "") -> str:
            attr = name.lower()
            if settings is not None and hasattr(settings, attr):
                val = getattr(settings, attr)
                if hasattr(val, "get_secret_value"):
                    return str(val.get_secret_value())
                return str(val)
            return os.getenv(name, default)

        raw_allowed = _env("TA_DEV_ALLOWED_COURSES", "")
        allowed = tuple(item.strip() for item in raw_allowed.split(",") if item.strip())
        return cls(
            docs_root=_env("TA_DOCS_ROOT", "uploads/teaching/docs"),
            pdfs_root=_env("TA_PDFS_ROOT", "uploads/teaching/PDF"),
            collection_name=_env("TA_MILVUS_COLLECTION", "teaching_assistant_chunks"),
            embedding_api_key=_env("EMBEDDING_API_KEY", ""),
            embedding_base_url=_env("EMBEDDING_BASE_URL", ""),
            embedding_model=_env("EMBEDDING_MODEL", ""),
            embedding_dim=int(_env("EMBEDDING_DIM", "1024")),
            embedding_timeout=float(_env("EMBEDDING_TIMEOUT", "30")),
            rerank_api_key=_env("RERANK_API_KEY", ""),
            rerank_base_url=_env("RERANK_BASE_URL", ""),
            rerank_model=_env("RERANK_MODEL", ""),
            rerank_timeout=float(_env("RERANK_TIMEOUT", "15")),
            prompt_version=_env("TA_PROMPT_VERSION", "v1"),
            cache_ttl_seconds=int(_env("TA_CACHE_TTL_DAYS", "7")) * 24 * 3600,
            min_evidence_score=float(_env("TA_MIN_SEMANTIC_SIM", "0.45")),
            vector_top_k=int(_env("TA_VECTOR_TOP_K", "12")),
            keyword_top_k=int(_env("TA_KEYWORD_TOP_K", "12")),
            rerank_top_k=int(_env("TA_TOP_K", "5")),
            max_chunk_chars=int(_env("TA_CHUNK_SIZE", "700")),
            overlap_chars=int(_env("TA_CHUNK_OVERLAP", "80")),
            dev_allowed_courses=allowed,
        )
