"""Markdown 结构化解析、稳定章节锚点、页码追踪与递归切块。"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from contexts.teaching_assistant.domain.models import AnchorItem, DocumentChunk

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_PAGE_MARKER_RE = re.compile(r"<!--\s*page\s*:\s*(\d+)\s*-->", re.IGNORECASE)
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；.!?;])\s*")


_NOISE_ONLY_RE = re.compile(r"[A-Za-z\u4e00-\u9fff]")


def _clean_heading_title(raw: str) -> str:
    title = raw.strip()
    if title.startswith("**") and title.endswith("**") and len(title) > 4:
        title = title[2:-2].strip()
    return title


def make_reader_anchor(heading_path: Sequence[str], *, occurrence: int = 0) -> str:
    """根据完整章节路径生成确定性的前端阅读锚点。"""
    joined = "-".join(part.strip() for part in heading_path if part.strip())
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", joined.lower())
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if not slug:
        slug = "section"
    if occurrence > 0:
        return f"{slug}-{occurrence + 1}"
    return slug


@dataclass(frozen=True)
class _Section:
    heading_path: tuple[str, ...]
    reader_anchor: str
    page_number: int
    body: str


def _split_sections(markdown_text: str) -> tuple[list[AnchorItem], list[_Section]]:
    lines = markdown_text.splitlines()
    anchors: list[AnchorItem] = []
    sections: list[_Section] = []
    seen_anchors: dict[str, int] = {}

    heading_stack: list[tuple[int, str]] = []
    current_page = 0
    section_page = 0
    current_anchor = "document-start"
    buffer: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    def flush_section() -> None:
        text = "\n".join(buffer).strip()
        buffer.clear()
        if not text:
            return
        path = tuple(title for _, title in heading_stack)
        sections.append(
            _Section(
                heading_path=path,
                reader_anchor=current_anchor,
                page_number=section_page,
                body=text,
            )
        )

    for line in lines:
        fence_match = _FENCE_RE.match(line)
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
            buffer.append(line)
            continue

        if not in_fence:
            page_match = _PAGE_MARKER_RE.search(line)
            if page_match:
                current_page = int(page_match.group(1))
                if not buffer:
                    section_page = current_page
                continue

            heading_match = _HEADING_RE.match(line)
            if heading_match:
                flush_section()
                level = len(heading_match.group(1))
                title = _clean_heading_title(heading_match.group(2))
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, title))
                path = tuple(item for _, item in heading_stack)
                base_anchor = make_reader_anchor(path)
                occ = seen_anchors.get(base_anchor, 0)
                seen_anchors[base_anchor] = occ + 1
                current_anchor = make_reader_anchor(path, occurrence=occ)
                section_page = current_page
                anchors.append(
                    AnchorItem(
                        heading_path=path,
                        reader_anchor=current_anchor,
                        page_number=current_page,
                    )
                )
                continue

        if not buffer and section_page == 0:
            section_page = current_page
        buffer.append(line)

    flush_section()
    return anchors, sections


def extract_anchors(markdown_text: str) -> list[AnchorItem]:
    """提取 Markdown 文档全部章节锚点目录。"""
    anchors, _ = _split_sections(markdown_text)
    return anchors


def _is_table_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and "|" in stripped[1:]


def _split_atomic_blocks(body: str) -> list[tuple[str, int | None]]:
    """把正文拆成独立原子块（代码块、表格或普通文本块），并跟踪块起始页码。"""
    blocks: list[tuple[str, int | None]] = []
    lines = body.splitlines()
    i = 0
    active_page: int | None = None

    while i < len(lines):
        line = lines[i]
        page_match = _PAGE_MARKER_RE.search(line)
        if page_match:
            active_page = int(page_match.group(1))
            i += 1
            continue

        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            f_char, f_len = marker[0], len(marker)
            block_lines = [line]
            block_page = active_page
            i += 1
            while i < len(lines):
                block_lines.append(lines[i])
                close_match = _FENCE_RE.match(lines[i])
                if close_match and close_match.group(1)[0] == f_char and len(close_match.group(1)) >= f_len:
                    i += 1
                    break
                i += 1
            blocks.append(("\n".join(block_lines).strip(), block_page))
            continue

        if _is_table_line(line):
            block_lines = [line]
            block_page = active_page
            i += 1
            while i < len(lines) and _is_table_line(lines[i]):
                block_lines.append(lines[i])
                i += 1
            blocks.append(("\n".join(block_lines).strip(), block_page))
            continue

        if not line.strip():
            i += 1
            continue

        para_lines: list[str] = []
        para_page = active_page
        while i < len(lines):
            cur = lines[i]
            if not cur.strip() or _FENCE_RE.match(cur) or _is_table_line(cur):
                break
            p_match = _PAGE_MARKER_RE.search(cur)
            if p_match:
                active_page = int(p_match.group(1))
                if not para_lines:
                    para_page = active_page
                i += 1
                continue
            para_lines.append(cur)
            i += 1
        text = "\n".join(para_lines).strip()
        if text:
            blocks.append((text, para_page))

    return blocks


def _is_atomic_block(text: str) -> bool:
    stripped = text.lstrip()
    if stripped.startswith(("```", "~~~")):
        return True
    lines = text.splitlines()
    return len(lines) >= 2 and all(_is_table_line(line) for line in lines)


def _split_oversized_prose(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if len(sentences) > 1:
        parts: list[str] = []
        current = ""
        for sent in sentences:
            candidate = f"{current} {sent}".strip() if current else sent
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    parts.append(current)
                if len(sent) > max_chars:
                    parts.extend(_split_oversized_prose(sent, max_chars, overlap_chars))
                    current = ""
                else:
                    current = sent
        if current:
            parts.append(current)
        return parts

    step = max(1, max_chars - max(0, overlap_chars))
    return [text[idx : idx + max_chars].strip() for idx in range(0, len(text), step) if text[idx : idx + max_chars].strip()]


def _chunk_section(
    section: _Section,
    max_chars: int,
    overlap_chars: int,
) -> list[tuple[tuple[str, ...], str, int, str]]:
    blocks = _split_atomic_blocks(section.body)
    result: list[tuple[tuple[str, ...], str, int, str]] = []
    current_parts: list[str] = []
    current_len = 0
    current_page = section.page_number

    def flush_current() -> None:
        nonlocal current_len
        if current_parts:
            joined = "\n\n".join(current_parts).strip()
            if _NOISE_ONLY_RE.search(joined):
                result.append(
                    (
                        section.heading_path,
                        section.reader_anchor,
                        current_page,
                        joined,
                    )
                )
            current_parts.clear()
            current_len = 0

    for block_text, block_page in blocks:
        effective_page = block_page if block_page is not None else section.page_number
        atomic = _is_atomic_block(block_text)
        if len(block_text) > max_chars and not atomic:
            flush_current()
            for piece in _split_oversized_prose(block_text, max_chars, overlap_chars):
                if _NOISE_ONLY_RE.search(piece):
                    result.append((section.heading_path, section.reader_anchor, effective_page, piece))
            continue

        projected = current_len + len(block_text) + (2 if current_parts else 0)
        if current_parts and projected > max_chars:
            prev_tail = ""
            if overlap_chars > 0 and not atomic and not _is_atomic_block(current_parts[-1]):
                prev_tail = current_parts[-1][-overlap_chars:].strip()
            flush_current()
            current_page = effective_page
            if prev_tail and len(prev_tail) + 2 + len(block_text) <= max_chars:
                current_parts.append(prev_tail)
                current_len = len(prev_tail)

        if not current_parts:
            current_page = effective_page
        current_parts.append(block_text)
        current_len += len(block_text) + (2 if len(current_parts) > 1 else 0)

    flush_current()
    return result


def split_markdown_to_chunks(
    markdown_text: str,
    *,
    document_id: str,
    document_title: str,
    document_version: int,
    course_id: str,
    chapter_id: str = "",
    max_chars: int = 700,
    overlap_chars: int = 80,
) -> list[DocumentChunk]:
    """按 Markdown 章节递归切分，保护代码块/表格不被截断并保留页码与锚点。"""
    if max_chars <= 0:
        raise ValueError("max_chars 必须大于 0")
    if overlap_chars < 0:
        raise ValueError("overlap_chars 不能为负数")

    _, sections = _split_sections(markdown_text)
    raw_chunks: list[tuple[tuple[str, ...], str, int, str]] = []
    for section in sections:
        raw_chunks.extend(_chunk_section(section, max_chars, overlap_chars))

    chunks: list[DocumentChunk] = []
    for idx, (heading_path, reader_anchor, page_number, content) in enumerate(raw_chunks):
        chunk_id = str(uuid5(NAMESPACE_URL, f"{document_id}:v{document_version}:{idx}"))
        chunks.append(
            DocumentChunk(
                chunk_id=chunk_id,
                document_id=document_id,
                document_title=document_title,
                document_version=document_version,
                course_id=course_id,
                chapter_id=chapter_id,
                content=content,
                heading_path=heading_path,
                reader_anchor=reader_anchor,
                page_number=page_number,
            )
        )
    return chunks


def format_chunk_for_embedding(chunk: DocumentChunk) -> str:
    """将章节路径拼入待向量化文本，提高检索召回精度而不污染原 quote。"""
    if chunk.heading_path:
        header = " > ".join(chunk.heading_path)
        return f"[{chunk.document_title} | {header}]\n{chunk.content}"
    return f"[{chunk.document_title}]\n{chunk.content}"
