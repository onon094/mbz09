"""Single configuration source; legacy environment names remain accepted."""

import os
import sys
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
        hide_input_in_errors=True,  # 配置校验报错也不打印可能包含 Key 的原始输入。
    )
    app_name: str = "mabangzhi-ai-platform"
    app_env: Literal["dev", "test", "staging", "prod", "production"] = "dev"
    app_version: str = "0.1.0"
    debug: bool = Field(False, validation_alias=AliasChoices("APP_DEBUG", "DEBUG"))
    app_host: str = "127.0.0.1"
    app_port: int = Field(8000, ge=1, le=65535)
    api_prefix: str = "/api/v1"
    app_timezone: str = "Asia/Shanghai"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        validation_alias=AliasChoices("CORS_ALLOWED_ORIGINS", "CORS_ORIGINS"),
    )
    database_url: str = Field("sqlite+aiosqlite:///./data/app.db", repr=False)
    db_echo: bool = Field(False, validation_alias=AliasChoices("DATABASE_ECHO", "DB_ECHO"))
    db_pool_size: int = Field(10, ge=1)
    db_max_overflow: int = Field(20, ge=0)
    db_pool_timeout: float = Field(30, gt=0)
    db_pool_recycle: int = Field(1800, ge=1)
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_temperature: float = Field(0.7, ge=0, le=2)
    llm_max_tokens: int = Field(8192, ge=1)
    llm_timeout_seconds: float = Field(
        60, gt=0, validation_alias=AliasChoices("LLM_TIMEOUT", "LLM_TIMEOUT_SECONDS")
    )
    llm_max_retries: int = Field(2, ge=0, le=5)
    milvus_uri: str = Field("./data/vector.db", repr=False)
    milvus_token: SecretStr = SecretStr("")
    milvus_timeout: float = Field(10, gt=0)
    # 课程真实路由及认证参数尚未提供；只配置通用连接，不编造业务端点。
    course_api_base_url: str = ""
    course_api_timeout: float = Field(10, gt=0)
    embedding_api_key: SecretStr = SecretStr("")
    embedding_base_url: str = ""
    embedding_model: str = ""
    embedding_dim: int = Field(1024, ge=1)
    embedding_timeout: float = Field(30, gt=0)
    rerank_api_key: SecretStr = SecretStr("")
    rerank_base_url: str = ""
    rerank_model: str = ""
    rerank_timeout: float = Field(15, gt=0)
    anonymous_sales_enabled: bool = True
    anonymous_rate_limit: int = Field(60, ge=1)
    platform_api_base_url: str = ""
    platform_use_system_proxy: bool = False
    #: 平台账号是本平台唯一身份来源（本项目为老师平台开发，不建独立账号体系）。
    #: 配置了平台地址时默认只走平台；置 True 才允许回退本站运维账号（应急开关）。
    local_login_enabled: bool = Field(
        False, validation_alias=AliasChoices("LOCAL_LOGIN_ENABLED", "ALLOW_LOCAL_LOGIN")
    )
    #: 平台登录后服务端保存平台 token 的时长（秒），用于代取课程/视频。
    #: 平台 token 不落浏览器，只在本机缓存里按用户存放。
    platform_token_ttl_seconds: int = Field(7 * 86400, ge=60)
    #: 需要后台权限的平台手机号（逗号分隔，允许空）。
    #: 用字符串而不是 list：pydantic-settings 会把 list 当 JSON 解析，
    #: 空值或 `138x,139x` 写法会在读取环境变量阶段直接抛 JSONDecodeError，服务起不来。
    platform_admin_mobiles: str = ""
    redis_enabled: bool = False
    redis_url: str = Field("redis://localhost:6379/0", repr=False)
    redis_key_prefix: str = "mbz"
    redis_connect_timeout: float = Field(2, gt=0)
    redis_socket_timeout: float = Field(2, gt=0)
    cache_backend: Literal["memory", "redis"] = "memory"
    cache_default_ttl: int = Field(300, ge=1)
    cache_max_entries: int = Field(10000, ge=1)
    memory_backend: Literal["memory", "redis"] = "memory"
    memory_max_messages: int = Field(50, ge=1)
    memory_ttl: int = Field(1800, ge=1)
    memory_max_sessions: int = Field(10000, ge=1)
    jwt_secret_key: SecretStr = SecretStr("")
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(30, ge=1)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["text", "json"] = "text"
    http_timeout: float = Field(10, gt=0)
    http_max_retries: int = Field(2, ge=0, le=5)

    @field_validator("app_env", mode="before")
    @classmethod
    def environment_alias(cls, value):
        return {"development": "dev", "testing": "test"}.get(value, value)

    @field_validator("platform_api_base_url", "embedding_base_url", "rerank_base_url")
    @classmethod
    def service_url(cls, value):
        from urllib.parse import urlsplit

        if value:
            parsed = urlsplit(value)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.username
                or parsed.password
            ):
                raise ValueError("服务地址必须是无内嵌凭证的HTTP(S) URL")
        return value

    @field_validator("database_url")
    @classmethod
    def database_driver(cls, value: str) -> str:
        if value.startswith("sqlite://"):
            return value.replace("sqlite://", "sqlite+aiosqlite://", 1)
        if value.startswith("mysql://"):
            return value.replace("mysql://", "mysql+asyncmy://", 1)
        if not value.startswith(
            ("sqlite+aiosqlite://", "mysql+asyncmy://", "postgresql+asyncpg://")
        ):
            raise ValueError(
                "DATABASE_URL requires sqlite+aiosqlite, mysql+asyncmy or postgresql+asyncpg"
            )
        return value

    @field_validator("app_timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @field_validator("api_prefix")
    @classmethod
    def valid_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value.endswith("/"):
            raise ValueError("API_PREFIX must start with / and have no trailing slash")
        return value

    @model_validator(mode="after")
    def valid_backends(self):
        if (
            self.cache_backend == "redis" or self.memory_backend == "redis"
        ) and not self.redis_enabled:
            raise ValueError("Redis backend requires REDIS_ENABLED=true")
        # 开发环境允许先启动基础接口，缺少模型配置在实际调用时明确报错。
        if self.app_env in {"prod", "production"}:
            key = self.jwt_secret_key.get_secret_value()
            if (
                len(key) < 32
                or len(set(key)) < 12
                or any(v in key.lower() for v in ("changeme", "password", "example"))
            ):
                raise ValueError(
                    "Production requires a strong JWT_SECRET_KEY of at least 32 characters"
                )
            if self.debug or self.db_echo or "*" in self.cors_origins:
                raise ValueError("Production must disable debug/SQL echo and wildcard CORS")
            if "database_url" not in self.model_fields_set:
                raise ValueError("Production requires explicit DATABASE_URL")
        return self

    @property
    def app_debug(self) -> bool:
        return self.debug

    @property
    def database_echo(self) -> bool:
        return self.db_echo

    @property
    def llm_timeout(self) -> float:
        return self.llm_timeout_seconds

    @property
    def cors_allowed_origins(self) -> list[str]:
        return self.cors_origins

    @property
    def platform_direct_origin(self) -> str:
        """Windows 本地开发避免继承失效的桌面代理，保留显式网络配置。"""
        if (
            self.app_env == "dev" and sys.platform == "win32"
            and not self.platform_use_system_proxy
            and not any(os.getenv(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"))
        ):
            return self.platform_api_base_url
        return ""

    @property
    def platform_admin_mobile_list(self) -> list[str]:
        """`PLATFORM_ADMIN_MOBILES=138x,139x` → ['138x', '139x']。"""
        return [item.strip() for item in self.platform_admin_mobiles.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
