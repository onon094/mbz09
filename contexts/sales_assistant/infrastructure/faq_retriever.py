"""FAQ 本地检索：读 data/faq.md，按 ### 切条，用“用字重合度”打分找最相关的。

这是纯确定性代码，不依赖向量库 / 网络。以后要换成向量检索，只要实现同一个
FaqRetrieverPort 接口即可，业务层（application）不用改。

2026-12-12 改进（修复“答非所问”的问题）：
- 以前只看“单个字有没有出现”，所以问“包就业吗”会命中“考研还是就业”（只因为都有“就业”两个字）。
- 现在同时看“相邻两个字”有没有连着出现（例如“就业”两个字挨在一起才算），
  并且每条 FAQ 可以在 faq.md 里写一行“关键词：…”，补充用户可能的各种问法。
"""

import re
from pathlib import Path

from contexts.sales_assistant.domain.ports import FaqEntry

# 数据文件：faq.md
_FAQ_PATH = Path(__file__).resolve().parents[1] / "data" / "faq.md"

# 命中阈值：相似度低于这个分数，视为“没命中”，业务层会走兜底话术
SCORE_THRESHOLD = 0.5

# faq.md 里“关键词行”的开头。写成这样的一行不会算进答案，而是用来帮助匹配
_KEYWORD_PREFIXES = ("关键词：", "关键词:")

# “口头语”：这些词几乎每个问题都会有，但对判断“用户在问什么”没有帮助，比较前先去掉。
# 注意：长的词要写在前面（先去掉“能不能”，再去掉“吗”）
_STOP_WORDS = (
    "能不能",
    "可不可以",
    "有没有",
    "怎么样",
    "怎样",
    "什么是",
    "请问",
    "一下",
    "你们",
    "怎么",
    "什么",
    "如何",
    "是否",
    "可以",
    "能否",
    "多少",
    "吗",
    "呢",
    "啊",
    "呀",
    "吧",
    "哈",
    "哦",
)

# 相隔比例：某条 FAQ 的分数如果不到“最高分”的这个比例，就认为关系不大，不再返回
_RELATIVE_KEEP_RATIO = 0.7


def parse_faq_file(path: Path) -> list[tuple[FaqEntry, str]]:
    """把 faq.md 按 ### 切成一条条 FAQ（纯函数，谁都能调用）。

    faq.md 里每条 FAQ 的写法：
        ### 问题
        关键词：同义问法1、同义问法2      <- 这一行可有可无
        答案第一行
        答案第二行

    返回：
        [(FAQ 条目, 关键词文字), ...]，没有关键词行时关键词文字是空字符串
    """
    entries: list[tuple[FaqEntry, str]] = []
    question: str | None = None      # 当前这条 FAQ 的问题
    keywords = ""                    # 当前这条 FAQ 的关键词
    answer_lines: list[str] = []     # 当前这条 FAQ 的答案

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("###"):
            # 遇到新的一条：先把上一条存起来
            if question is not None and answer_lines:
                entries.append(
                    (FaqEntry(question=question, answer="\n".join(answer_lines).strip()), keywords)
                )
            question = line[3:].strip()
            keywords = ""
            answer_lines = []
        elif question is not None and not answer_lines and line.startswith(_KEYWORD_PREFIXES):
            # 这是紧跟在问题下面的“关键词”行：去掉开头，只留下关键词本身
            keywords = line[len(_KEYWORD_PREFIXES[0]):].strip()
        elif question is not None:
            answer_lines.append(raw)

    # 存最后一条
    if question is not None and answer_lines:
        entries.append(
            (FaqEntry(question=question, answer="\n".join(answer_lines).strip()), keywords)
        )

    return entries


class FaqFileSource:
    """FaqSourcePort 的「读 faq.md」实现，给「FAQ 重建」用例用。

    ZG-08：把“解析 faq.md”这件事从应用层挪到基础设施，应用层只依赖端口
    （domain.ports.FaqSourcePort），不再 import 这个文件里的东西。
    """

    def __init__(self, faq_path: Path | None = None) -> None:
        self._path = Path(faq_path or _FAQ_PATH)

    def load(self) -> list[tuple[FaqEntry, str]]:
        """读 faq.md 并解析成 [(FAQ 条目, 关键词), ...]。"""
        return parse_faq_file(self._path)


class LocalFaqRetriever:
    """本地 FAQ 检索器：按用户问题和 FAQ 的用字重合度打分。

    热加载：后台 `POST /admin/faqs/rebuild` 会原子重写 faq.md。这里在每次检索前比对
    文件 mtime，变化就重新解析，因此后台改完 FAQ 不需要重启服务，也不会读到半截文件
    （发布器用临时文件 + os.replace 落盘）。
    """

    def __init__(self, faq_path: Path | None = None, score_threshold: float = SCORE_THRESHOLD) -> None:
        self.score_threshold = score_threshold
        self._path = Path(faq_path or _FAQ_PATH)
        self._mtime: float | None = None
        # 每一项是 (FAQ 条目, 这条 FAQ 的“匹配文本”)。匹配文本 = 问题 + 关键词，都是整理过的形式
        self._items: list[tuple[FaqEntry, str]] = []
        self._reload(force=True)

    def _reload(self, *, force: bool = False) -> None:
        try:
            mtime = self._path.stat().st_mtime
        except OSError:
            # 文件缺失时保留已有内容（首次则为空），不影响服务启动
            if force:
                self._items = []
            return
        if not force and self._mtime == mtime:
            return
        self._items = []
        for entry, keywords in parse_faq_file(self._path):
            match_text = self._normalize(f"{entry.question} {keywords}")
            self._items.append((entry, match_text))
        self._mtime = mtime

    @staticmethod
    def _normalize(text: str) -> str:
        """把一句话整理成方便比较的形式：转小写、去掉标点和空格、去掉口头语。

        例："Can 试听吗？" -> "can试听"
        """
        # 只保留中文、英文、数字，其余（标点、空格、斜杠等）全部去掉
        text = re.sub(r"[^\u4e00-\u9fa5a-z0-9]+", "", text.lower())
        # 去掉口头语
        for word in _STOP_WORDS:
            text = text.replace(word, "")
        return text

    @classmethod
    def _score(cls, question: str, match_text: str) -> float:
        """算用户问题和某条 FAQ 的“用字重合度”，0~1 之间。

        分数由两部分各占一半组成：
        1. 单字覆盖率：用户问题里的字，有多少出现在这条 FAQ 里；
        2. 相邻两字覆盖率：用户问题里相邻的两个字（如“就业”），有多少连着出现在这条 FAQ 里。
           有了这一项，就不会再出现“都有‘就业’两个字就算匹配”的误判。
        """
        query = cls._normalize(question)
        if not query or not match_text:
            return 0.0

        # ---- 第 1 部分：单字覆盖率 ----
        query_chars = set(query)
        char_coverage = len(query_chars & set(match_text)) / len(query_chars)

        # ---- 第 2 部分：相邻两字覆盖率 ----
        # 把 "包就业" 拆成 {"包就", "就业"}
        pairs = {query[index : index + 2] for index in range(len(query) - 1)}
        if pairs:
            pair_coverage = sum(1 for pair in pairs if pair in match_text) / len(pairs)
        else:
            pair_coverage = 0.0

        return 0.5 * char_coverage + 0.5 * pair_coverage

    def search(self, question: str, top_k: int = 3) -> list[FaqEntry]:
        """找出最相关的几条 FAQ（分数达到阈值的才返回，按分数从高到低）。"""
        self._reload()
        scored: list[FaqEntry] = []
        for entry, match_text in self._items:
            score = self._score(question, match_text)
            if score >= self.score_threshold:
                scored.append(FaqEntry(question=entry.question, answer=entry.answer, score=score))

        # 分数从高到低排序
        scored.sort(key=lambda item: item.score, reverse=True)
        if not scored:
            return []  # 一条都没达到阈值：视为“没命中”

        # 分数比最高分低太多的条目，说明和问题关系不大，去掉它们，避免干扰大模型
        best_score = scored[0].score
        scored = [item for item in scored if item.score >= best_score * _RELATIVE_KEEP_RATIO]
        return scored[:top_k]
