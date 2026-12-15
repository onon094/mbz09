/**
 * Markdown token 解析（零依赖、不产出 HTML）。
 *
 * 助教回答与课件正文都走这条通道：产出结构化 token，由 Vue 模板插值渲染，
 * 全程不拼 HTML、不用 v-html——题干/回答里的 `<script>` 只会当文本显示，
 * 并且 `[n]` 引用角标与标题锚点能挂在 token 流上。
 *
 * 单独成文件是刻意的：`utils/markdown.js` 里的 markdown-it + highlight.js 约 380KB，
 * 只能被异步的 SharedMarkdown 用到；业务组件引这里，避免把渲染库拖进首屏主包。
 *
 * 支持：标题、段落、有序/无序列表、代码块、行内代码、加粗、链接、引用、
 * 分割线、表格、引用角标 `[1]`，跳过 `<!-- page: n -->` 页码注释。
 */

const INLINE_PATTERN = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\[\d{1,2}\])/g

/** 行内 token：text / strong / code / link / cite。 */
export function parseInline(text) {
  const source = String(text ?? '')
  const tokens = []
  let lastIndex = 0
  let match

  INLINE_PATTERN.lastIndex = 0
  while ((match = INLINE_PATTERN.exec(source)) !== null) {
    if (match.index > lastIndex) {
      tokens.push({ type: 'text', text: source.slice(lastIndex, match.index) })
    }

    const raw = match[0]
    if (raw.startsWith('**')) {
      tokens.push({ type: 'strong', text: raw.slice(2, -2) })
    } else if (raw.startsWith('`')) {
      tokens.push({ type: 'code', text: raw.slice(1, -1) })
    } else if (raw.includes('](')) {
      const link = raw.match(/^\[([^\]]+)\]\(([^)]+)\)$/)
      tokens.push({ type: 'link', text: link?.[1] ?? raw, href: link?.[2] ?? '#' })
    } else {
      const cite = raw.match(/^\[(\d{1,2})\]$/)
      tokens.push({ type: 'cite', index: Number(cite?.[1] || 0) })
    }

    lastIndex = match.index + raw.length
  }

  if (lastIndex < source.length) {
    tokens.push({ type: 'text', text: source.slice(lastIndex) })
  }

  return tokens
}

const isBlank = (line) => !line.trim()
const isFence = (line) => /^\s*```/.test(line)
const isHeading = (line) => /^#{1,6}\s+/.test(line.trim())
const isHr = (line) => /^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(line)
const isQuote = (line) => /^\s*>\s?/.test(line)
const isList = (line) => /^\s*([-*+]|\d+\.)\s+/.test(line)
const isTableRow = (line) => line.includes('|') && line.trim().startsWith('|')
const isTableDivider = (line) => /^\s*\|?[\s:|-]+\|?\s*$/.test(line) && line.includes('-')

/**
 * 解析为块级 token。
 * @param {string} markdown
 * @returns {Array<object>}
 */
export function parseMarkdown(markdown) {
  const lines = String(markdown ?? '')
    .replace(/\r\n/g, '\n')
    .split('\n')
  const blocks = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index]

    if (isBlank(line)) {
      index += 1
      continue
    }

    // 页码注释 <!-- page: 1 --> 不进正文
    if (/^\s*<!--.*-->\s*$/.test(line)) {
      index += 1
      continue
    }

    if (isFence(line)) {
      const lang = line.trim().replace(/^```/, '').trim()
      const body = []
      index += 1
      while (index < lines.length && !isFence(lines[index])) {
        body.push(lines[index])
        index += 1
      }
      index += 1 // 跳过结束围栏
      blocks.push({ type: 'code', lang, text: body.join('\n') })
      continue
    }

    if (isHeading(line)) {
      const match = line.trim().match(/^(#{1,6})\s+(.*)$/)
      blocks.push({
        type: 'heading',
        level: match[1].length,
        text: match[2].trim(),
        inline: parseInline(match[2].trim()),
      })
      index += 1
      continue
    }

    if (isHr(line)) {
      blocks.push({ type: 'hr' })
      index += 1
      continue
    }

    if (isQuote(line)) {
      const body = []
      while (index < lines.length && isQuote(lines[index])) {
        body.push(lines[index].replace(/^\s*>\s?/, ''))
        index += 1
      }
      blocks.push({ type: 'quote', inline: parseInline(body.join(' ')) })
      continue
    }

    if (isTableRow(line) && index + 1 < lines.length && isTableDivider(lines[index + 1])) {
      const head = splitRow(line)
      index += 2
      const rows = []
      while (index < lines.length && isTableRow(lines[index])) {
        rows.push(splitRow(lines[index]))
        index += 1
      }
      blocks.push({
        type: 'table',
        head: head.map(parseInline),
        rows: rows.map((row) => row.map(parseInline)),
      })
      continue
    }

    if (isList(line)) {
      const ordered = /^\s*\d+\.\s+/.test(line)
      const items = []
      while (index < lines.length && isList(lines[index])) {
        const match = lines[index].match(/^(\s*)([-*+]|\d+\.)\s+(.*)$/)
        const indent = match[1].replace(/\t/g, '  ').length
        items.push({
          level: Math.min(2, Math.floor(indent / 2)),
          inline: parseInline(match[3]),
        })
        index += 1
      }
      blocks.push({ type: 'list', ordered, items })
      continue
    }

    // 段落：收集到空行或下一个块开始
    const paragraph = []
    while (
      index < lines.length &&
      !isBlank(lines[index]) &&
      !isFence(lines[index]) &&
      !isHeading(lines[index]) &&
      !isList(lines[index]) &&
      !isQuote(lines[index]) &&
      !isHr(lines[index])
    ) {
      paragraph.push(lines[index].trim())
      index += 1
    }
    blocks.push({ type: 'paragraph', inline: parseInline(paragraph.join(' ')) })
  }

  return blocks
}

function splitRow(line) {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim())
}

/**
 * 标题 → 锚点（与后端 reader_anchor 同一规则）。
 * 仅在锚点表里找不到对应标题时作为兜底，不用于替代后端返回值。
 */
export function anchorize(heading) {
  return String(heading)
    .trim()
    .toLowerCase()
    .replace(/[·•]/g, '')
    .replace(/[，。、；：？！,.;:?!"'“”‘’（）()《》【】「」…—]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
}

/**
 * 标题文本 → 锚点映射。
 * 后端 anchors 里带 heading_path，取最后一级标题做键，最稳。
 */
export function buildHeadingAnchorMap(anchors = []) {
  const map = {}
  anchors.forEach((anchor) => {
    const last = anchor?.heading_path?.at(-1)
    if (last && anchor.reader_anchor) map[String(last).trim()] = anchor.reader_anchor
  })
  return map
}

/**
 * 按后端 reader_anchor 提取对应章节（从命中标题起到下一同级/更高级标题前），
 * 避免点一条出处时右侧阅读器直接把整份长讲义全部渲染出来。
 */
export function extractSectionByAnchor(markdown, targetAnchor, headingAnchors = {}) {
  const source = String(markdown ?? '')
  const target = String(targetAnchor ?? '').trim()
  if (!source || !target) {
    return { found: false, markdown: source, totalLines: 0, sectionLines: 0 }
  }

  const lines = source.replace(/\r\n/g, '\n').split('\n')
  let inFence = false
  let matchedStart = -1
  let matchedLevel = 0
  let matchedEnd = lines.length

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i]
    if (/^\s*```/.test(line)) {
      inFence = !inFence
      continue
    }
    if (inFence) continue

    const match = line.trim().match(/^(#{1,6})\s+(.+)$/)
    if (!match) continue

    const level = match[1].length
    const text = match[2].trim()
    const anchor = headingAnchors[text] || anchorize(text)

    if (matchedStart === -1) {
      if (anchor === target) {
        matchedStart = i
        matchedLevel = level
      }
    } else if (level <= matchedLevel) {
      matchedEnd = i
      break
    }
  }

  if (matchedStart === -1) {
    return { found: false, markdown: source, totalLines: lines.length, sectionLines: lines.length }
  }

  const slicedLines = lines.slice(matchedStart, matchedEnd)
  const sliced = slicedLines.join('\n').trim()
  if (!sliced) {
    return { found: false, markdown: source, totalLines: lines.length, sectionLines: lines.length }
  }

  return {
    found: true,
    markdown: sliced,
    totalLines: lines.length,
    sectionLines: slicedLines.length,
  }
}
