/**
 * 极简 Markdown 解析（无依赖、无 v-html）。
 *
 * 为什么自己写：项目不允许新增依赖，而助教回答与课件正文都是 Markdown。
 * 为了安全，解析结果只产出「结构化 token」，由 Vue 模板插值渲染，
 * 全程不拼接 HTML，题干/回答里的 <script> 只会当文本显示。
 *
 * 支持范围（够用且可验证）：
 * 标题、段落、有序/无序列表、代码块、行内代码、加粗、链接、引用、分割线、表格、
 * 以及回答里的引用角标 `[1]`。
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
