<script setup>
import { computed, nextTick, ref, watch } from 'vue'

import { buildHeadingAnchorMap } from '@/utils/markdownToken'

import MarkdownBody from './MarkdownBody.vue'

/**
 * 课件 Markdown 阅读面板。
 *
 * 核心要求（智能助教需求 §3.5）：
 * - 只用出处里的 document_id 取正文，前端不拼磁盘路径；
 * - 按 anchors 给标题挂 id，自动滚动到 reader_anchor；
 * - 高亮 quote 命中的原文；
 * - 锚点失效（课件更新）时**不白屏**，在顶部固定展示快照里的 heading_path / 页码 / 原文。
 */
const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  document: { type: Object, default: null },
  /* { anchor, quote, heading_path, page_number } */
  focus: { type: Object, default: null },
})

const emit = defineEmits(['close', 'retry'])

const bodyRef = ref(null)
const anchorMissing = ref(false)

const headingAnchors = computed(() =>
  props.document?.anchors ? buildHeadingAnchorMap(props.document.anchors) : {},
)

const snapshot = computed(() => {
  if (!anchorMissing.value || !props.focus) return null
  const { heading_path: headingPath, page_number: pageNumber, quote } = props.focus
  if (!headingPath?.length && !quote) return null
  return { headingPath: headingPath || [], pageNumber: pageNumber || 0, quote: quote || '' }
})

watch(
  () => [props.open, props.document?.document_id, props.focus?.anchor, props.loading],
  async () => {
    if (!props.open) return
    await nextTick()
    locate()
  },
)

function locate() {
  anchorMissing.value = false
  const anchor = props.focus?.anchor
  const container = bodyRef.value
  if (!container || !anchor) return

  const target = container.querySelector(`[id="${cssEscape(anchor)}"]`)
  if (!target) {
    // 锚点在当前版本里找不到：保留顶部快照，正文照常显示。
    anchorMissing.value = true
    container.scrollTop = 0
    return
  }

  // 部分环境（jsdom、旧浏览器）没有 scrollTo，直接改 scrollTop 兜底，
  // 否则定位失败会抛错并中断后续渲染。
  if (typeof container.scrollTo === 'function') {
    container.scrollTo({ top: Math.max(0, target.offsetTop - 12), behavior: 'smooth' })
  } else {
    container.scrollTop = Math.max(0, target.offsetTop - 12)
  }
}

/** 锚点是后端生成的 slug，可能含点号等字符，属性选择器需要转义。 */
function cssEscape(value) {
  if (typeof CSS !== 'undefined' && typeof CSS.escape === 'function') return CSS.escape(value)
  return String(value).replace(/["\\]/g, '\\$&')
}
</script>

<template>
  <aside v-if="open" class="reader" aria-label="课件阅读">
    <header class="reader__head">
      <div class="reader__id">
        <p class="reader__title">{{ document?.document_title || '课件原文' }}</p>
        <p class="reader__sub">
          <template v-if="document">第 {{ document.document_version }} 版</template>
          <template v-else>加载中…</template>
        </p>
      </div>
      <button type="button" class="reader__close" aria-label="关闭课件阅读" @click="emit('close')">
        ×
      </button>
    </header>

    <div v-if="loading" class="reader__state">正在加载课件正文…</div>

    <div v-else-if="error" class="reader__state reader__state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="emit('retry')">重新加载</button>
    </div>

    <template v-else>
      <!-- 锚点失效兜底：快照信息置顶，正文照样可读 -->
      <div v-if="snapshot" class="snapshot" role="status">
        <p class="snapshot__title">当前版本中未找到原位置，以下是引用时的定位信息</p>
        <p v-if="snapshot.headingPath.length" class="snapshot__row">
          章节：{{ snapshot.headingPath.join(' > ') }}
        </p>
        <p v-if="snapshot.pageNumber" class="snapshot__row">页码：P.{{ snapshot.pageNumber }}</p>
        <p v-if="snapshot.quote" class="snapshot__quote">{{ snapshot.quote }}</p>
      </div>

      <div ref="bodyRef" class="reader__body">
        <MarkdownBody
          v-if="document"
          :markdown="document.content_md"
          :heading-anchors="headingAnchors"
          :highlight="focus?.quote || ''"
        />
      </div>
    </template>
  </aside>
</template>

<style scoped>
.reader {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  border-left: 1px solid var(--border);
  background: var(--surface);
}

.reader__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
}

.reader__id {
  min-width: 0;
}

.reader__title {
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.reader__sub {
  font-size: 11px;
  color: var(--text-faint);
}

.reader__close {
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-faint);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.reader__close:hover {
  background: var(--surface-3);
  color: var(--text);
}

.reader__state {
  padding: var(--sp-5);
  color: var(--text-muted);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  align-items: flex-start;
}

.reader__state--error {
  color: var(--danger-600);
}

.snapshot {
  margin: var(--sp-3) var(--sp-4) 0;
  padding: var(--sp-3);
  border: 1px solid var(--warning-600);
  border-radius: var(--radius-sm);
  background: var(--warning-100);
  color: var(--warning-600);
  font-size: 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.snapshot__title {
  font-weight: 600;
}

.snapshot__quote {
  margin-top: var(--sp-1);
  color: var(--text);
  background: rgba(255, 255, 255, 0.6);
  border-radius: 4px;
  padding: 4px 6px;
}

.reader__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sp-4);
  scroll-behavior: smooth;
}
</style>
