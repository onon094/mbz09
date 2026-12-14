<script setup>
import { computed, ref } from 'vue'

import { anchorize, parseMarkdown } from '@/utils/markdownToken'

import InlineText from './InlineText.vue'

/**
 * Markdown 渲染（无依赖、无 v-html）。
 *
 * - 标题按 anchors 映射挂 `id`，供阅读页滚动定位；
 * - 代码块给「复制」按钮；
 * - `[n]` 引用角标点击后向父组件抛 cite 事件。
 */
const props = defineProps({
  markdown: { type: String, default: '' },
  /* { '1.1 知识碎片化': '1-1-知识碎片化' }，由 anchors 生成 */
  headingAnchors: { type: Object, default: () => ({}) },
  /* 需要高亮的原文片段（课件阅读页用） */
  highlight: { type: String, default: '' },
  /* 聊天气泡里用紧凑排版 */
  compact: { type: Boolean, default: false },
})

const emit = defineEmits(['cite'])

const blocks = computed(() => parseMarkdown(props.markdown))
const copiedIndex = ref(-1)

function headingId(text) {
  return props.headingAnchors[String(text).trim()] || anchorize(text)
}

async function copyCode(block, index) {
  try {
    await navigator.clipboard.writeText(block.text)
    copiedIndex.value = index
    setTimeout(() => {
      if (copiedIndex.value === index) copiedIndex.value = -1
    }, 1500)
  } catch {
    copiedIndex.value = -1
  }
}

/** h1 在阅读页是文档标题层级，正文里统一降一档，避免压过页面标题。 */
function headingTag(level) {
  return `h${Math.min(6, Number(level) + 1)}`
}
</script>

<template>
  <div class="md" :class="{ 'md--compact': compact }">
    <template v-for="(block, index) in blocks" :key="index">
      <component :is="headingTag(block.level)" v-if="block.type === 'heading'" :id="headingId(block.text)" class="md__h">
        <InlineText :tokens="block.inline" :highlight="highlight" @cite="emit('cite', $event)" />
      </component>

      <p v-else-if="block.type === 'paragraph'" class="md__p">
        <InlineText :tokens="block.inline" :highlight="highlight" @cite="emit('cite', $event)" />
      </p>

      <div v-else-if="block.type === 'code'" class="md__code">
        <div class="md__code-head">
          <span class="md__code-lang">{{ block.lang || 'code' }}</span>
          <button type="button" class="md__copy" @click="copyCode(block, index)">
            {{ copiedIndex === index ? '已复制' : '复制代码' }}
          </button>
        </div>
        <pre><code>{{ block.text }}</code></pre>
      </div>

      <ul v-else-if="block.type === 'list' && !block.ordered" class="md__list">
        <li v-for="(item, itemIndex) in block.items" :key="itemIndex" :style="{ marginLeft: `${item.level * 16}px` }">
          <InlineText :tokens="item.inline" :highlight="highlight" @cite="emit('cite', $event)" />
        </li>
      </ul>

      <ol v-else-if="block.type === 'list' && block.ordered" class="md__list md__list--ordered">
        <li v-for="(item, itemIndex) in block.items" :key="itemIndex" :style="{ marginLeft: `${item.level * 16}px` }">
          <InlineText :tokens="item.inline" :highlight="highlight" @cite="emit('cite', $event)" />
        </li>
      </ol>

      <blockquote v-else-if="block.type === 'quote'" class="md__quote">
        <InlineText :tokens="block.inline" :highlight="highlight" @cite="emit('cite', $event)" />
      </blockquote>

      <div v-else-if="block.type === 'table'" class="md__table-wrap">
        <table class="md__table">
          <thead>
            <tr>
              <th v-for="(cell, cellIndex) in block.head" :key="cellIndex">
                <InlineText :tokens="cell" :highlight="highlight" @cite="emit('cite', $event)" />
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, rowIndex) in block.rows" :key="rowIndex">
              <td v-for="(cell, cellIndex) in row" :key="cellIndex">
                <InlineText :tokens="cell" :highlight="highlight" @cite="emit('cite', $event)" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <hr v-else-if="block.type === 'hr'" class="md__hr" />
    </template>
  </div>
</template>

<style scoped>
.md {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text);
  word-break: break-word;
}

.md--compact {
  font-size: 13px;
  line-height: 1.7;
}

.md__h {
  margin: var(--sp-4) 0 var(--sp-2);
  font-size: 16px;
  font-weight: 650;
  line-height: 1.4;
}

.md--compact .md__h {
  margin: var(--sp-3) 0 var(--sp-1);
  font-size: 14px;
}

.md__h:first-child {
  margin-top: 0;
}

.md__p {
  margin: 0 0 var(--sp-2);
  white-space: pre-wrap;
}

.md__p:last-child {
  margin-bottom: 0;
}

.md__list {
  margin: 0 0 var(--sp-2);
  padding-left: var(--sp-5);
}

.md__list--ordered {
  list-style: decimal;
}

.md__quote {
  margin: 0 0 var(--sp-2);
  padding: var(--sp-2) var(--sp-3);
  border-left: 3px solid var(--brand-500);
  background: var(--brand-50);
  color: var(--text-muted);
}

.md__code {
  margin: 0 0 var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  background: #1e2230;
}

.md__code-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px var(--sp-3);
  background: rgba(255, 255, 255, 0.06);
}

.md__code-lang {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.6);
  text-transform: lowercase;
}

.md__copy {
  border: none;
  background: transparent;
  color: rgba(255, 255, 255, 0.72);
  font-size: 11px;
  cursor: pointer;
}

.md__copy:hover {
  color: #fff;
}

.md__code pre {
  margin: 0;
  padding: var(--sp-3);
  overflow-x: auto;
}

.md__code code {
  color: #e6e9f2;
  font-size: 12.5px;
  line-height: 1.7;
  white-space: pre;
}

.md__table-wrap {
  margin: 0 0 var(--sp-3);
  overflow-x: auto;
}

.md__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.md__table th,
.md__table td {
  border: 1px solid var(--border);
  padding: 6px var(--sp-2);
  text-align: left;
  vertical-align: top;
}

.md__table th {
  background: var(--surface-2);
  font-weight: 600;
}

.md__hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: var(--sp-3) 0;
}

/* 阅读页标题在锚点定位时留出顶部间距 */
.md__h :deep(a) {
  color: inherit;
}
</style>
