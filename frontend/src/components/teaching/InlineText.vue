<script setup>
import { computed } from 'vue'

/**
 * 行内富文本渲染。
 *
 * 输入是 utils/markdown.js 解析出的 token 数组，输出为纯 Vue 模板插值，
 * 全程不拼 HTML：回答里的 <script> 只会当文本显示。
 * 额外支持「引用高亮」：在课件阅读页把 quote 命中的片段标出来。
 */
const props = defineProps({
  tokens: { type: Array, default: () => [] },
  highlight: { type: String, default: '' },
})

const emit = defineEmits(['cite'])

/** 把 token 摊平成可渲染片段；文本 token 再按高亮词切分。 */
const parts = computed(() => {
  const result = []
  const rawQuote = String(props.highlight || '').trim()

  const findMatchedNeedle = (text) => {
    if (!rawQuote) return ''
    if (text.includes(rawQuote)) return rawQuote
    // 后端 quote 可能跨多行或长达 240 字：拆成有辨识度的子句逐一匹配
    const sentenceClauses = rawQuote
      .split(/[\r\n。！？；;!?]+/)
      .map((item) => item.trim())
      .filter((item) => item.length >= 6)
    const spaceClauses = rawQuote
      .split(/\s+/)
      .map((item) => item.trim())
      .filter((item) => item.length >= 6)
    const candidates = [...new Set([...sentenceClauses, ...spaceClauses])]
      .sort((a, b) => b.length - a.length)
      .slice(0, 10)
    return candidates.find((clause) => text.includes(clause)) || ''
  }

  props.tokens.forEach((token) => {
    if (token.type !== 'text' || !rawQuote) {
      result.push({ kind: token.type, text: token.text, href: token.href, index: token.index })
      return
    }

    const text = token.text
    const needle = findMatchedNeedle(text)
    if (!needle) {
      result.push({ kind: 'text', text })
      return
    }

    let cursor = 0
    let found = text.indexOf(needle)
    while (found !== -1) {
      if (found > cursor) result.push({ kind: 'text', text: text.slice(cursor, found) })
      result.push({ kind: 'mark', text: needle })
      cursor = found + needle.length
      found = text.indexOf(needle, cursor)
    }
    if (cursor < text.length) result.push({ kind: 'text', text: text.slice(cursor) })
  })

  return result
})

function onCite(index) {
  if (index) emit('cite', index)
}
</script>

<template>
  <template v-for="(part, index) in parts" :key="index">
    <strong v-if="part.kind === 'strong'">{{ part.text }}</strong>
    <code v-else-if="part.kind === 'code'" class="inline-code">{{ part.text }}</code>
    <a v-else-if="part.kind === 'link'" :href="part.href" target="_blank" rel="noopener noreferrer">
      {{ part.text }}
    </a>
    <button
      v-else-if="part.kind === 'cite'"
      type="button"
      class="cite"
      :aria-label="`查看第 ${part.index} 条出处`"
      @click="onCite(part.index)"
    >
      [{{ part.index }}]
    </button>
    <mark v-else-if="part.kind === 'mark'" class="quote-mark">{{ part.text }}</mark>
    <template v-else>{{ part.text }}</template>
  </template>
</template>

<style scoped>
.inline-code {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--surface-3);
  font-size: 0.92em;
}

.cite {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 4px;
  margin: 0 1px;
  border: none;
  border-radius: 4px;
  background: var(--brand-100);
  color: var(--brand-700);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  vertical-align: 1px;
}

.cite:hover {
  background: var(--brand-600);
  color: #fff;
}

.quote-mark {
  background: #fff3bf;
  color: inherit;
  padding: 1px 2px;
  border-radius: 3px;
}

a {
  color: var(--brand-600);
  text-decoration: underline;
  text-underline-offset: 2px;
}
</style>
