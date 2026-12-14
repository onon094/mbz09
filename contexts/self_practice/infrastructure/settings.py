"""self_practice 模块私有配置。

本文件属于 self_practice 的 infrastructure 层，集中读取设计说明书 §7.3.6 / §13.4
要求的开关与阈值。公共 Settings 不含这些业务项，因此使用模块私有环境变量，不改
根配置、不加公共依赖：

- ``PRACTICE_QUOTA_ENABLED``：每日限额开关，默认 true；生产环境关闭直接拒绝启动；
- ``COURSE_SOURCE``：request / mock / http，未配置时 dev/test 用 mock、staging/prod 用 http；
- ``MOCK_COURSE_FILE``：虚拟快照路径，默认 ``docs/模拟题库数据.json``；
- ``COURSE_MOCK_FALLBACK``：http 失败是否回退 mock，默认 true；
- ``COURSE_API_TOKEN``：真实课程接口凭证，只从环境读取，不落库、不写日志；
- ``EXAM_EXPECTED_ITEM_COUNT``：考试期望素材条数，默认 8，仅用于 warnings。
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from contexts.self_practice.domain import rules
from shared.infrastructure.config.settings import Settings

# 模块私有环境变量名，避免与其他模块冲突。
QUOTA_ENABLED_ENV = "PRACTICE_QUOTA_ENABLED"
COURSE_SOURCE_ENV = "COURSE_SOURCE"
MOCK_COURSE_FILE_ENV = "MOCK_COURSE_FILE"
COURSE_MOCK_FALLBACK_ENV = "COURSE_MOCK_FALLBACK"
COURSE_API_TOKEN_ENV = "COURSE_API_TOKEN"
EXAM_EXPECTED_ITEM_COUNT_ENV = "EXAM_EXPECTED_ITEM_COUNT"

# 仓库默认快照路径：contexts/self_practice/infrastructure/settings.py -> 仓库根。
DEFAULT_MOCK_COURSE_FILE = Path(__file__).resolve().parents[3] / "docs" / "模拟题库数据.json"
# 合法的素材来源。
VALID_COURSE_SOURCES = ("request", "mock", "http")
# 生产环境标识。
PRODUCTION_ENVS = ("prod", "production")


def _env_bool(name: str, default: bool) -> bool:
    """读取布尔环境变量，只接受常见真/假写法。

    参数:
        name: 环境变量名。
        default: 未配置时的默认值。

    返回:
        bool: 解析结果。

    异常:
        ValueError: 配置值不是可识别的布尔文本。
    """
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} 必须是 true/false")


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    """读取整数环境变量并校验下界。

    参数:
        name: 环境变量名。
        default: 未配置时的默认值。
        minimum: 允许的最小值。

    返回:
        int: 解析结果。

    异常:
        ValueError: 不是整数或小于下界。
    """
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc
    if value < minimum:
        raise ValueError(f"{name} 不能小于 {minimum}")
    return value


@dataclass(frozen=True)
class PracticeSettings:
    """练习模块的运行配置；构造后只读，可由 api 装配时创建一次。"""

    quota_enabled: bool
    course_source: str
    mock_course_file: Path
    mock_fallback: bool
    course_api_token: str = field(repr=False)
    course_api_base_url: str
    exam_expected_item_count: int = 8
    max_context_chars: int = rules.MAX_CONTEXT_CHARS
    practice_item_max_chars: int = rules.PRACTICE_ITEM_MAX_CHARS
    exam_summary_max_chars: int = rules.EXAM_SUMMARY_MAX_CHARS

    @classmethod
    def from_shared(cls, settings: Settings) -> "PracticeSettings":
        """从公共 Settings 与模块环境变量构造配置。

        参数:
            settings: 公共 Settings，提供 app_env 与 course_api_base_url。

        返回:
            PracticeSettings: 校验完成的模块配置。

        异常:
            ValueError: 素材来源非法、布尔/整数配置非法，或生产环境关闭限额。
        """
        app_env = settings.app_env
        source = os.environ.get(COURSE_SOURCE_ENV, "").strip().lower()
        if not source:
            source = "http" if app_env in {"staging", *PRODUCTION_ENVS} else "mock"
        if source not in VALID_COURSE_SOURCES:
            raise ValueError(f"{COURSE_SOURCE_ENV} 必须是 request/mock/http")
        quota_enabled = _env_bool(QUOTA_ENABLED_ENV, True)
        # 生产环境必须保留限额，避免无上限调用模型。
        if app_env in PRODUCTION_ENVS and not quota_enabled:
            raise ValueError("生产环境不得关闭 PRACTICE_QUOTA_ENABLED")
        mock_file_raw = os.environ.get(MOCK_COURSE_FILE_ENV, "").strip()
        return cls(
            quota_enabled=quota_enabled,
            course_source=source,
            mock_course_file=Path(mock_file_raw).expanduser()
            if mock_file_raw
            else DEFAULT_MOCK_COURSE_FILE,
            mock_fallback=_env_bool(COURSE_MOCK_FALLBACK_ENV, True),
            course_api_token=os.environ.get(COURSE_API_TOKEN_ENV, "").strip(),
            course_api_base_url=settings.course_api_base_url,
            exam_expected_item_count=_env_int(EXAM_EXPECTED_ITEM_COUNT_ENV, 8, 1),
        )
