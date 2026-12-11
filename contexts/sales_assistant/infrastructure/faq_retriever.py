"""FAQ 本地检索：读 data/faq.md，按 ### 切条，用“字符重合度”打分找最相关的。

这是纯确定性代码，不依赖向量库 / 网络。以后要换成向量检索，只要实现同一个
FaqRetrieverPort 接口即可，业务层（application）不用改。
"""

from pathlib import Path

from contexts.sales_assistant.domain.ports import FaqEntry

# 数据文件：faq.md
_FAQ_PATH = Path(__file__).resolve().parents[1] / "data" / "faq.md"

# 命中阈值：相似度低于这个分数，视为“没命中”，业务层会走兜底话术
SCORE_THRESHOLD = 0.35


class LocalFaqRetriever:
    """本地 FAQ 检索器：按用户问题和 FAQ 问题的字符重合度打分。"""

    def __init__(self, faq_path: Path | None = None, score_threshold: float = SCORE_THRESHOLD) -> None:
        self.score_threshold = score_threshold
        self._entries = self._load(faq_path or _FAQ_PATH)

    @staticmethod
    def _load(path: Path) -> list[FaqEntry]:
        """把 faq.md 按 ### 切成一条条 FAQ（### 那行是问题，下面若干行是答案）。"""
        entries: list[FaqEntry] = []
        question: str | None = None
        answer_lines: list[str] = []

        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("###"):
                # 遇到新的一条：先把上一条存起来
                if question is not None and answer_lines:
                    entries.append(
                        FaqEntry(question=question, answer="\n".join(answer_lines).strip())
                    )
                question = line[3:].strip()
                answer_lines = []
            elif question is not None:
                answer_lines.append(raw)

        # 存最后一条
        if question is not None and answer_lines:
            entries.append(FaqEntry(question=question, answer="\n".join(answer_lines).strip()))

        return entries

    @staticmethod
    def _score(question: str, faq_question: str) -> float:
        """算用户问题和某条 FAQ 问题的“字符重合度”，0~1 之间。"""
        query_chars = set(question)
        if not query_chars:
            return 0.0
        overlap = query_chars & set(faq_question)
        return len(overlap) / len(query_chars)

    def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        """找出最相关的几条 FAQ（分数达到阈值的才返回，按分数从高到低）。"""
        scored: list[FaqEntry] = []
        for entry in self._entries:
            score = self._score(question, entry.question)
            if score >= self.score_threshold:
                scored.append(FaqEntry(question=entry.question, answer=entry.answer, score=score))

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]
