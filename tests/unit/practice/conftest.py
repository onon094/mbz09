"""practice 单元测试夹具：隔离本机质量门禁环境变量。"""

import pytest

from contexts.exam_paper_generation.infrastructure.quality import (
    QUALITY_REVIEW_MODE_ENV,
)


@pytest.fixture(autouse=True)
def clean_quality_review_mode(monkeypatch):
    """删除本机可能存在的质量门禁开关，保证默认 off 且测试可重复。"""
    monkeypatch.delenv(QUALITY_REVIEW_MODE_ENV, raising=False)
