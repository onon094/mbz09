"""离线 PDF 转带页码标记 Markdown 及文档清洗工具（PyMuPDF）。"""

import argparse
import re
from pathlib import Path

_WATERMARK_RE = re.compile(
    r"(?:#{1,6}\s*)?(?:~~|\*\*)?\s*(?:"
    r"老?师\s*[（(]?\s*(?:vx|微信)?\s*[:：]*\s*1\d{10}\s*[)）]?"
    r"|(?:vx|微信)\s*[:：]+\s*1\d{10}\s*[)）]?"
    r"|\b13640933610\s*[)）]?"
    r")\s*(?:~~|\*\*)?",
    re.IGNORECASE,
)
_STANDALONE_TEACHER_WX_RE = re.compile(r"^\s*(?:#{1,6}\s*)?老师微信[:：]?\s*$")
_PICTURE_COMMENT_RE = re.compile(r"<!--\s*(?:Start|End)\s+of\s+picture\s+text\s*-->", re.IGNORECASE)
_HTML_INLINE_TAG_RE = re.compile(r"</?(?:mark|u)>", re.IGNORECASE)
_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_PAGE_MARKER_RE = re.compile(r"^<!--\s*page\s*:\s*(\d+)\s*-->$", re.IGNORECASE)
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_NUMBERED_PREFIX_RE = re.compile(r"^(\d+(?:\.\d+)*)(?:[.、]|\s)\s*(.+)$")
_BOLD_LINE_RE = re.compile(r"^\*\*(.+?)\*\*$")
_DOTTED_PLAIN_HEADING_RE = re.compile(r"^(\d+\.\d+(?:\.\d+)*)\s+(.+)$")


def _clean_page_text(text: str) -> str:
    safe_text = text.encode("utf-8", errors="ignore").decode("utf-8")
    lines = [line.rstrip() for line in safe_text.replace("\r\n", "\n").splitlines()]
    cleaned: list[str] = []
    blank_count = 0
    for line in lines:
        if not line.strip():
            blank_count += 1
            if blank_count <= 1:
                cleaned.append("")
            continue
        blank_count = 0
        cleaned.append(line)
    return "\n".join(cleaned).strip()


def _normalize_heading_line(line: str) -> str:
    heading_match = _HEADING_LINE_RE.match(line)
    if heading_match:
        level = len(heading_match.group(1))
        title = heading_match.group(2).replace("**", "").strip()

        num_match = _NUMBERED_PREFIX_RE.match(title)
        if num_match:
            num_part, rest = num_match.group(1), num_match.group(2).strip()
            # 排除图表坐标轴数字（如 "2.9 7.4 5.3 ..."）或公式碎片
            if not rest or rest[0].isdigit() or "|" in title or "°" in title:
                return title
            depth = min(4, num_part.count(".") + 1)
            return f"{'#' * depth} {title}"

        # 去掉被 OCR 误识别为标题的普通陈述句、公式/图表轴碎片或超长碎片
        if (
            len(title) > 45
            or title.endswith(("。", "！", "!", "；", ";", "，", ","))
            or "http://" in title
            or "https://" in title
            or "|" in title
            or "°" in title
            or "=" in title
        ):
            return title
        return f"{'#' * level} {title}"

    bold_match = _BOLD_LINE_RE.match(line)
    if bold_match:
        inner = bold_match.group(1).strip()
        num_match = _NUMBERED_PREFIX_RE.match(inner)
        if num_match and len(inner) <= 60 and not inner.endswith(("。", "，", ",", ";", "；")):
            depth = min(4, num_match.group(1).count(".") + 1)
            return f"{'#' * depth} {inner}"

    dotted_match = _DOTTED_PLAIN_HEADING_RE.match(line)
    if dotted_match:
        num_part, rest = dotted_match.group(1), dotted_match.group(2).strip()
        if len(line) <= 55 and not rest.endswith(("。", "，", ",", ";", "；")):
            depth = min(4, num_part.count(".") + 1)
            return f"{'#' * depth} {num_part} {rest}"

    return line


def clean_markdown_text(markdown_text: str) -> str:
    """清洗转换后 Markdown 中的水印、HTML 噪音、孤立页脚页码与混乱标题层级。"""
    safe_text = markdown_text.encode("utf-8", errors="ignore").decode("utf-8")
    raw_lines = safe_text.replace("\r\n", "\n").splitlines()

    expanded_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for raw in raw_lines:
        fence_match = _FENCE_RE.match(raw)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            expanded_lines.append(raw)
            continue

        line = _PICTURE_COMMENT_RE.sub("", raw)
        line = _HTML_INLINE_TAG_RE.sub("", line)
        if not in_fence:
            line = _BR_TAG_RE.sub("\n", line)
        for sub in line.split("\n"):
            sub_clean = _WATERMARK_RE.sub("", sub)
            if not in_fence:
                if _STANDALONE_TEACHER_WX_RE.match(sub_clean):
                    continue
                sub_stripped = _normalize_heading_line(sub_clean.strip())
                expanded_lines.append(sub_stripped)
            else:
                expanded_lines.append(sub_clean.rstrip())

    # 移除紧贴下一页 <!-- page: N --> 之前或文末的孤立纯数字页脚
    filtered_lines: list[str] = []
    total = len(expanded_lines)
    for idx, line in enumerate(expanded_lines):
        if line.isdigit() and len(line) <= 4:
            # 向前找下一个非空行，如果是 page marker 或已到文末，视为页脚噪音移除
            next_non_empty = ""
            for lookahead in range(idx + 1, total):
                if expanded_lines[lookahead].strip():
                    next_non_empty = expanded_lines[lookahead].strip()
                    break
            if not next_non_empty or _PAGE_MARKER_RE.match(next_non_empty):
                continue
        filtered_lines.append(line)

    merged = "\n".join(filtered_lines)
    merged = re.sub(r"\n{3,}", "\n\n", merged).strip()
    return (merged + "\n") if merged else ""


def convert_pdf_to_markdown_text(pdf_path: str | Path) -> str:
    """整本高效提取 PDF 为 Markdown，并按页插入 <!-- page: N --> 锚点并清洗。"""
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    parts: list[str] = []
    try:
        try:
            import pymupdf4llm

            page_chunks = pymupdf4llm.to_markdown(doc, page_chunks=True, show_progress=False)
            for idx, item in enumerate(page_chunks, start=1):
                meta = item.get("metadata") or {}
                page_no = int(meta.get("page_number") or idx)
                page_body = _clean_page_text(str(item.get("text", "")))
                parts.append(
                    f"<!-- page: {page_no} -->\n{page_body}"
                    if page_body
                    else f"<!-- page: {page_no} -->"
                )
        except ImportError:
            for page_idx in range(len(doc)):
                page_no = page_idx + 1
                page_body = _clean_page_text(str(doc[page_idx].get_text("text")))
                parts.append(
                    f"<!-- page: {page_no} -->\n{page_body}"
                    if page_body
                    else f"<!-- page: {page_no} -->"
                )
    finally:
        doc.close()

    return clean_markdown_text("\n\n".join(parts))


def batch_convert_pdfs(
    pdfs_dir: str | Path,
    output_dir: str | Path,
    *,
    overwrite: bool = False,
) -> list[Path]:
    """批量将目录下 PDF 转为同名的带页码 .md 文件。"""
    src_root = Path(pdfs_dir)
    dst_root = Path(output_dir)
    dst_root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for pdf_file in sorted(src_root.glob("*.pdf")):
        target = dst_root / f"{pdf_file.stem}.md"
        if target.exists() and target.stat().st_size > 0 and not overwrite:
            continue
        md_text = convert_pdf_to_markdown_text(pdf_file)
        tmp_target = target.with_suffix(".md.tmp")
        tmp_target.write_text(md_text, encoding="utf-8")
        tmp_target.replace(target)
        written.append(target)
    return written


def clean_existing_markdown_dir(docs_dir: str | Path) -> list[Path]:
    """对已转换生成的 Markdown 目录执行原地清洗（无需重跑 OCR）。"""
    root = Path(docs_dir)
    updated: list[Path] = []
    for md_file in sorted(root.glob("*.md")):
        raw = md_file.read_text(encoding="utf-8")
        cleaned = clean_markdown_text(raw)
        if cleaned != raw:
            tmp_file = md_file.with_suffix(".md.tmp")
            tmp_file.write_text(cleaned, encoding="utf-8")
            tmp_file.replace(md_file)
            updated.append(md_file)
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="将 PDF 课件离线转换为带页码标记的 Markdown")
    parser.add_argument("--src", default="uploads/teaching/PDF", help="PDF 源目录")
    parser.add_argument("--dst", default="uploads/teaching/docs", help="Markdown 输出目录")
    parser.add_argument("--overwrite", action="store_true", help="是否覆盖已存在的 .md 文件")
    parser.add_argument(
        "--clean-only",
        action="store_true",
        help="仅对 dst 目录下已有的 .md 文件执行清洗与标题校准",
    )
    args = parser.parse_args()
    if args.clean_only:
        files = clean_existing_markdown_dir(args.dst)
        print(f"已清洗 {len(files)} 份 Markdown 课件：{args.dst}")
        return
    files = batch_convert_pdfs(args.src, args.dst, overwrite=args.overwrite)
    print(f"已转换 {len(files)} 份课件到 {args.dst}")


if __name__ == "__main__":
    main()
