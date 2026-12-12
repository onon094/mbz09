"""领域服务：聚合、组装、判定、兜底归因、证据构建。"""

from .answer_aggregator import (
    BEIJING_OFFSET,
    bucket_by_local_date,
    has_chapter,
    local_date,
    session_stats,
    type_stats,
)
from .evidence_builder import build_evidence, describe_evidence
from .fallback_attribution import FallbackAttribution
from .profile_assembler import assemble_profile
from .scoring import ScoringConfig, effective_weight, group_by_chapter, weighted_accuracy
from .trend_aggregator import aggregate_trend
from .weakness_detector import (
    ChapterAccuracy,
    compute_chapter_accuracy,
    detect_weaknesses,
)

__all__ = [
    "BEIJING_OFFSET",
    "bucket_by_local_date",
    "has_chapter",
    "local_date",
    "session_stats",
    "type_stats",
    "build_evidence",
    "describe_evidence",
    "FallbackAttribution",
    "assemble_profile",
    "ScoringConfig",
    "effective_weight",
    "group_by_chapter",
    "weighted_accuracy",
    "aggregate_trend",
    "ChapterAccuracy",
    "compute_chapter_accuracy",
    "detect_weaknesses",
]
