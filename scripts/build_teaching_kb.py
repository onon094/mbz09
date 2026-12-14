"""把 docs/知识库 下的 Markdown 灌入助教向量库（Milvus Lite）。

为什么是脚本而不是应用启动时自动执行：
- 向量化要调用外部 Embedding（按量计费），自动执行会在每次重启时重复烧钱；
- 课件是**受控资产**，入库应当是一次显式的运维动作，可审计、可回滚。

用法：
    # 1) 先把 .env 的 TA_DOCS_ROOT 指向 Markdown 的根目录（默认 docs）
    #    TA_DOCS_ROOT=docs
    # 2) 全量入库（已 ready 且内容未变的文档会跳过）
    python -m scripts.build_teaching_kb
    # 3) 只灌知识库目录，并指定课程 ID
    python -m scripts.build_teaching_kb --docs-dir 知识库 --course-id ai-fullstack
    # 4) 强制重算（改了切块参数时用）
    python -m scripts.build_teaching_kb --force

产物：
- knowledge_document 中每个文档一条记录（status=ready / chunk_count / version）；
- Milvus collection `teaching_assistant_chunks` 中的切片向量；
- 终端打印 processed / skipped / failed / total_chunks。
"""

import argparse
import asyncio
import sys
from pathlib import Path

from contexts.teaching_assistant.application.kb_service import (
    KnowledgeBaseService,
    RebuildTarget,
)
from contexts.teaching_assistant.infrastructure.config import TeachingConfig
from contexts.teaching_assistant.infrastructure.document_repository import SqlDocumentRepository
from contexts.teaching_assistant.infrastructure.embedding_adapter import (
    OpenAICompatibleEmbeddingAdapter,
)
from contexts.teaching_assistant.infrastructure.markdown_loader import LocalMarkdownContentStore
from contexts.teaching_assistant.infrastructure.milvus_chunk_store import MilvusChunkStore
from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.db.session import create_engine
from shared.infrastructure.vectorstore import MilvusConnection

DEFAULT_COURSE_ID = "ai-fullstack"


def _targets(docs_root: Path, rel_dir: str, course_id: str, pattern: str) -> list[RebuildTarget]:
    base = docs_root / rel_dir if rel_dir else docs_root
    if not base.is_dir():
        raise SystemExit(f"知识库目录不存在：{base}（请检查 --docs-dir 与 TA_DOCS_ROOT）")
    files = sorted(p for p in base.glob(pattern) if p.is_file())
    if not files:
        raise SystemExit(f"{base} 下没有匹配 {pattern} 的文件")
    return [
        RebuildTarget(
            course_id=course_id,
            title=path.stem,
            # 相对 TA_DOCS_ROOT 的路径；LocalMarkdownContentStore 会做越界校验
            file_path=str(path.relative_to(docs_root)).replace("\\", "/"),
            file_type="md",
        )
        for path in files
    ]


async def main() -> int:
    parser = argparse.ArgumentParser(description="知识库 Markdown → 向量库")
    parser.add_argument("--docs-dir", default="知识库", help="相对 TA_DOCS_ROOT 的子目录")
    parser.add_argument("--course-id", default=DEFAULT_COURSE_ID)
    parser.add_argument("--pattern", default="*.md", help="文件匹配模式")
    parser.add_argument("--force", action="store_true", help="忽略 hash 强制重算")
    parser.add_argument("--limit", type=int, default=0, help="只处理前 N 个文件（调试用）")
    args = parser.parse_args()

    settings = get_settings()
    config = TeachingConfig.from_settings(settings)
    docs_root = Path(config.docs_root).expanduser().resolve()

    if not config.embedding_api_key or not config.embedding_base_url:
        raise SystemExit("未配置 EMBEDDING_API_KEY / EMBEDDING_BASE_URL，无法向量化")

    targets = _targets(docs_root, args.docs_dir, args.course_id, args.pattern)
    if args.limit:
        targets = targets[: args.limit]
    print(f"docs_root={docs_root}")
    print(f"course_id={args.course_id} files={len(targets)} collection={config.collection_name}")

    engine = create_engine(settings)
    from sqlalchemy.ext.asyncio import async_sessionmaker

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    connection = MilvusConnection(settings)
    try:
        service = KnowledgeBaseService(
            document_repo=SqlDocumentRepository(session_factory),
            document_content=LocalMarkdownContentStore(config.docs_root),
            embedding=OpenAICompatibleEmbeddingAdapter(
                api_key=config.embedding_api_key,
                base_url=config.embedding_base_url,
                model=config.embedding_model,
                dimensions=config.embedding_dim,
                timeout=config.embedding_timeout,
                batch_size=config.embedding_batch_size,
            ),
            vector_store=MilvusChunkStore(
                connection,
                collection_name=config.collection_name,
                embedding_dim=config.embedding_dim,
            ),
            max_chunk_chars=config.max_chunk_chars,
            overlap_chars=config.overlap_chars,
        )
        # 逐个文档执行，单个失败不影响其余（失败原因写回 knowledge_document）
        total = {"processed": 0, "skipped": 0, "failed": 0, "total_chunks": 0}
        errors: list[dict] = []
        for idx, target in enumerate(targets, start=1):
            result = await service.rebuild([target], force=args.force)
            total["processed"] += result["processed"]
            total["skipped"] += result["skipped"]
            total["failed"] += result["failed"]
            total["total_chunks"] += result["total_chunks"]
            errors.extend(result.get("errors", []))
            print(
                f"[{idx}/{len(targets)}] {target.title} "
                f"processed={result['processed']} skipped={result['skipped']} "
                f"chunks={result['total_chunks']}"
            )
        print("RESULT", total)
        if errors:
            print("ERRORS", errors, file=sys.stderr)
        return 0 if total["failed"] == 0 else 1
    finally:
        await connection.aclose()
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
