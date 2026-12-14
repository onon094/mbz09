/**
 * Markdown 的 HTML 通道：markdown-it + highlight.js，只给异步的 `SharedMarkdown` 用。
 *
 * 业务侧（助教回答、课件正文）请用 `@/utils/markdownToken` 的 token 通道：
 * 不拼 HTML、不用 v-html，且不会把渲染库拖进首屏主包。
 * 这里保留 re-export，仅为兼容既有 `@/utils/markdown` 引用与测试。
 */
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

/** HTML 通道：内容长度设上限，避免超长文档一次性渲染。 */
export function renderMarkdown(content) {
  return parser.render(String(content ?? '').slice(0, 200000))
}

export {
  anchorize,
  buildHeadingAnchorMap,
  parseInline,
  parseMarkdown,
} from './markdownToken.js'
