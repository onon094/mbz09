import { describe, expect, it } from 'vitest'

import { anchorize, buildHeadingAnchorMap, parseInline, parseMarkdown } from '@/utils/markdown'

/**
 * 自己写的 Markdown 解析必须满足两条底线：
 * 1. 不产出 HTML 字符串（组件全程模板插值，不用 v-html）；
 * 2. 引用角标 `[n]` 与链接要能被识别成独立 token，供点击溯源。
 */

describe('行内解析', () => {
  it('识别加粗、行内代码、链接与引用角标', () => {
    const tokens = parseInline('**重点** 与 `code` 见 [文档](https://a.b) 以及 [2]')

    expect(tokens.map((token) => token.type)).toEqual([
      'strong',
      'text',
      'code',
      'text',
      'link',
      'text',
      'cite',
    ])
    expect(tokens.find((token) => token.type === 'link')).toMatchObject({
      text: '文档',
      href: 'https://a.b',
    })
    expect(tokens.find((token) => token.type === 'cite')).toMatchObject({ type: 'cite', index: 2 })
  })

  it('纯文本原样返回，不丢字符', () => {
    expect(parseInline('没有标记的一句话')).toEqual([
      { type: 'text', text: '没有标记的一句话' },
    ])
  })

  it('空值不报错', () => {
    expect(parseInline(null)).toEqual([])
    expect(parseInline('')).toEqual([])
  })
})

describe('块级解析', () => {
  it('标题、段落、列表、代码块、引用、分割线各自成块', () => {
    const blocks = parseMarkdown(
      ['# 一级', '', '正文一段', '', '- 项目一', '- 项目二', '', '> 引文', '', '---', '', '```js', 'const a = 1', '```'].join(
        '\n',
      ),
    )

    expect(blocks.map((block) => block.type)).toEqual([
      'heading',
      'paragraph',
      'list',
      'quote',
      'hr',
      'code',
    ])
    expect(blocks[0]).toMatchObject({ level: 1, text: '一级' })
    expect(blocks[2].items).toHaveLength(2)
    expect(blocks[5]).toMatchObject({ lang: 'js', text: 'const a = 1' })
  })

  it('有序列表标记 ordered，便于渲染 ol', () => {
    const [list] = parseMarkdown('1. 第一步\n2. 第二步')
    expect(list.ordered).toBe(true)
    expect(list.items.map((item) => item.inline[0].text)).toEqual(['第一步', '第二步'])
  })

  it('表格解析出表头与数据行', () => {
    const [table] = parseMarkdown('| 名称 | 公式 |\n| --- | --- |\n| 正确率 | 对/总 |')
    expect(table.type).toBe('table')
    expect(table.head.map((cell) => cell[0].text)).toEqual(['名称', '公式'])
    expect(table.rows).toHaveLength(1)
  })

  it('课件页码注释不进正文', () => {
    const blocks = parseMarkdown('<!-- page: 3 -->\n\n正文')
    expect(blocks).toHaveLength(1)
    expect(blocks[0].type).toBe('paragraph')
  })

  it('HTML 标签只当普通文本，不产出可执行结构', () => {
    const blocks = parseMarkdown('<script>alert(1)</script>')
    expect(blocks[0].type).toBe('paragraph')
    // token 里只有 text，没有任何 html 字段
    expect(blocks[0].inline.every((token) => token.type === 'text')).toBe(true)
    expect(blocks[0].inline.map((token) => token.text).join('')).toContain('<script>')
  })
})

describe('锚点规则', () => {
  it('与后端一致：去标点、空格转连字符', () => {
    expect(anchorize('2. 知识图谱解决了什么问题？')).toBe('2-知识图谱解决了什么问题')
    expect(anchorize('  A  B  ')).toBe('a-b')
    expect(anchorize('知识、碎片（示例）')).toBe('知识碎片示例')
  })

  it('锚点表用最后一级标题做键', () => {
    const map = buildHeadingAnchorMap([
      { heading_path: ['2. 总览', '2.1 结构化表达'], reader_anchor: '2-1-结构化表达' },
      { heading_path: ['3. 小结'], reader_anchor: '3-小结' },
      { heading_path: [], reader_anchor: 'skip' },
    ])

    expect(map).toEqual({
      '2.1 结构化表达': '2-1-结构化表达',
      '3. 小结': '3-小结',
    })
  })
})
