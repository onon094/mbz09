import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js/lib/common'

const parser = new MarkdownIt({
  html: false,
  linkify: false,
  breaks: true,
  highlight(code, language) {
    if (language && hljs.getLanguage(language)) {
      return hljs.highlight(code, { language, ignoreIllegals: true }).value
    }
    return '' // markdown-it 将未知语言代码转义，禁止原样插入HTML
  },
})

export function renderMarkdown(content) {
  return parser.render(String(content ?? '').slice(0, 200000))
}
