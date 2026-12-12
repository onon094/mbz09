"""助教模块私有配置（复用 shared Settings，并补充未合入公共层的模块环境变量）。"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

_UNSET = object()


def _load_env_file_values(
    settings: object | None,
    env_file: str | Path | None | object,
) -> dict[str, str]:
    """补充读取 pydantic Settings(extra='ignore') 忽略的模块私有 .env 变量。"""
    if env_file is None:
        return {}
    if env_file is not _UNSET:
        path = Path(env_file)
        if not path.is_file():
            return {}
        return {k: v for k, v in dotenv_values(path).items() if v is not None}

    if os.getenv("PYTEST_CURRENT_TEST") or getattr(settings, "app_env", None) == "test":
        return {}

    for candidate in (Path.cwd() / ".env", Path(__file__).resolve().parents[3] / ".env"):
        if candidate.is_file():
            return {k: v for k, v in dotenv_values(candidate).items() if v is not None}
    return {}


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
    embedding_batch_size: int = 10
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
    enforce_external_course_permission: bool = True
    dev_allowed_courses: tuple[str, ...] = ()
    rate_limit_per_min: int = 20
    kb_endpoints_enabled: bool = True
    kb_admin_users: tuple[str, ...] = ()
    kb_admin_roles: tuple[str, ...] = ("admin", "super_admin", "kb_admin")

    @classmethod
    def from_settings(
        cls,
        settings: object | None = None,
        *,
        env_file: str | Path | None | object = _UNSET,
    ) -> "TeachingConfig":
        file_values = _load_env_file_values(settings, env_file)

        def _env(name: str, default: str = "") -> str:
            attr = name.lower()
            if settings is not None and hasattr(settings, attr):
                val = getattr(settings, attr)
                if hasattr(val, "get_secret_value"):
                    return str(val.get_secret_value())
                return str(val)
            env_val = os.getenv(name)
            if env_val is not None:
                return env_val
            if name in file_values:
                return file_values[name]
            return default

        raw_allowed = _env("TA_DEV_ALLOWED_COURSES", "")
        allowed = tuple(item.strip() for item in raw_allowed.split(",") if item.strip())
        raw_admin_users = _env("TA_KB_ADMIN_USERS", "")
        admin_users = tuple(item.strip() for item in raw_admin_users.split(",") if item.strip())
        raw_admin_roles = _env("TA_KB_ADMIN_ROLES", "admin,super_admin,kb_admin")
        admin_roles = tuple(item.strip() for item in raw_admin_roles.split(",") if item.strip())
        return cls(
            docs_root=_env("TA_DOCS_ROOT", "uploads/teaching/docs"),
            pdfs_root=_env("TA_PDFS_ROOT", "uploads/teaching/PDF"),
            collection_name=_env("TA_MILVUS_COLLECTION", "teaching_assistant_chunks"),
            embedding_api_key=_env("EMBEDDING_API_KEY", ""),
            embedding_base_url=_env("EMBEDDING_BASE_URL", ""),
            embedding_model=_env("EMBEDDING_MODEL", ""),
            embedding_dim=int(_env("EMBEDDING_DIM", "1024")),
            embedding_timeout=float(_env("EMBEDDING_TIMEOUT", "30")),
            embedding_batch_size=max(1, int(_env("EMBEDDING_BATCH_SIZE", "10"))),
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
            enforce_external_course_permission=_env("TA_ENFORCE_COURSE_PERMISSION", "true").lower()
            in {"1", "true", "yes"},
            dev_allowed_courses=allowed,
            rate_limit_per_min=max(0, int(_env("TA_RATE_LIMIT_PER_MIN", "20"))),
            kb_endpoints_enabled=_env("TA_KB_ENDPOINTS_ENABLED", "true").lower()
            in {"1", "true", "yes"},
            kb_admin_users=admin_users,
            kb_admin_roles=admin_roles or ("admin", "super_admin", "kb_admin"),
        )
