"""把FAQ 文档灌入 sales_faq 表并发布给销售助手（幂等）。

数据来源：
1. `docs/知识库/销售助手常见FAQ.md`（新增的正式 FAQ 文档，无关键词行）；
2. `contexts/sales_assistant/data/faq.md`（历史文件，含「关键词：」行）——
   按问题文本合并关键词，让新文档的条目也能被「包就业吗」这类口语命中。

行为：
- faq_id = sha256(分类|问题)[:12]；
- 已存在的词条**不覆盖答案**（避免把后台人工修改冲掉），只补关键词；
- 结束后调用 MarkdownFaqPublisher 重新发布 faq.md，销售助手无需重启。

用法：
    python -m scripts.seed_faq
    python -m scripts.seed_faq --dry-run
"""

import argparse
import asyncio
import hashlib
import re
from pathlib import Path

from sqlalchemy import select

from contexts.admin_console.domain.models import FaqItem
from contexts.admin_console.infrastructure.faq_publisher import MarkdownFaqPublisher
from shared.infrastructure.db import SessionLocal, transaction
from shared.infrastructure.db.models import SalesFaq
from shared.infrastructure.db.session import dispose_engine

FAQ_SOURCE = Path("docs/知识库/销售助手常见FAQ.md")
FAQ_KEYWORDS = Path("contexts/sales_assistant/data/faq.md")
PUBLISH_TARGET = Path("contexts/sales_assistant/data/faq.md")

CATEGORY_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("career", ("就业", "薪资", "待遇", "工作", "招聘", "简历", "35", "考研", "面试")),
    ("industry", ("行业", "泡沫", "前景", "AI岗位", "证书", "互联网")),
    ("study", ("学习", "课程", "上课", "零基础", "时间", "毕业", "老师", "视频", "网课", "自学", "书")),
    ("service", ("服务", "投诉", "跑路", "退款", "不满意", "有效期", "毕业设计")),
)


def classify(question: str) -> str:
    for category, words in CATEGORY_RULES:
        if any(word in question for word in words):
            return category
    return "enrollment"


def make_faq_id(category: str, question: str) -> str:
    return hashlib.sha256(f"{category}|{question}".strip().encode()).hexdigest()[:12]


def parse_entries(path: Path) -> list[tuple[str, str]]:
    """按 `### 问题` 切条，返回 [(问题, 答案)]；关键词行并入答案前剥离。"""
    if not path.is_file():
        raise SystemExit(f"FAQ 源文件不存在：{path}")
    entries: list[tuple[str, str]] = []
    question: str | None = None
    answer_lines: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("###"):
            if question and answer_lines:
                entries.append((question, "\n".join(answer_lines).strip()))
            question = line[3:].strip()
            answer_lines = []
        elif question is not None:
            if not answer_lines and line.startswith(("关键词：", "关键词:")):
                continue
            answer_lines.append(raw)
    if question and answer_lines:
        entries.append((question, "\n".join(answer_lines).strip()))
    return entries


def parse_keywords(path: Path) -> dict[str, str]:
    """从旧 faq.md 里取「问题 → 关键词」，用于补齐匹配能力。"""
    if not path.is_file():
        return {}
    mapping: dict[str, str] = {}
    question: str | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("###"):
            question = line[3:].strip()
        elif question and line.startswith(("关键词：", "关键词:")):
            # 前缀「关键词：」共 4 个字符（关键词 3 + 冒号 1），切片必须从 4 开始，
            # 否则会把冒号写进关键词，发布后变成「关键词：：xxx」。
            mapping[question] = line[4:].strip()
    return mapping


async def seed(*, dry_run: bool) -> int:
    entries = parse_entries(FAQ_SOURCE)
    keywords = parse_keywords(FAQ_KEYWORDS)
    # 归一化后再匹配关键词（全角/半角问号差异）
    normalized_keywords = {
        re.sub(r"\s+", "", q): kw for q, kw in keywords.items()
    }

    created = 0
    kept = 0
    async with SessionLocal() as session, transaction(session):
        for question, answer in entries:
            category = classify(question)
            faq_id = make_faq_id(category, question)
            kw = normalized_keywords.get(re.sub(r"\s+", "", question), "")
            existing = await session.get(SalesFaq, faq_id)
            if existing is not None:
                kept += 1
                if kw and not existing.keywords:
                    existing.keywords = kw
                continue
            created += 1
            if dry_run:
                continue
            session.add(
                SalesFaq(
                    faq_id=faq_id,
                    category=category,
                    question=question,
                    answer=answer,
                    keywords=kw,
                    status="active",
                )
            )
    print(f"FAQ 解析={len(entries)} 新建={created} 已存在={kept} dry_run={dry_run}")
    return created


async def publish() -> None:
    async with SessionLocal() as session:
        rows = (
            await session.execute(select(SalesFaq).where(SalesFaq.status == "active"))
        ).scalars().all()
    items = [
        FaqItem(
            faq_id=row.faq_id,
            category=row.category,
            question=row.question,
            answer=row.answer,
            keywords=row.keywords or "",
            status=row.status,
            published_rev=row.published_rev,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]
    target, chars = MarkdownFaqPublisher(PUBLISH_TARGET).publish(items, revision=1)
    print(f"已发布 {len(items)} 条 → {target}（{chars} 字符）")


async def main() -> None:
    parser = argparse.ArgumentParser(description="灌入销售 FAQ 并发布")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        await seed(dry_run=args.dry_run)
        if not args.dry_run:
            # 始终重发：即便没有新增，也保证 faq.md 与表内关键词一致（修复历史脏数据）
            await publish()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
