<script setup>
import { computed, nextTick, ref, watch } from 'vue'

import { buildHeadingAnchorMap, extractSectionByAnchor } from '@/utils/markdownToken'

import MarkdownBody from './MarkdownBody.vue'

/**
 * 课件 Markdown 阅读面板。
 *
 * 默认仅渲染当前引用命中的章节（聚焦精读，避免长讲义整篇瀑布流滚动条过细），
 * 同时支持一键切换到「完整讲义」，并在顶部固定展示章节路径与引用原文聚焦卡。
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
const viewMode = ref('section')
const quoteExpanded = ref(false)

const headingAnchors = computed(() =>
  props.document?.anchors ? buildHeadingAnchorMap(props.document.anchors) : {},
)

const sectionInfo = computed(() => {
  if (!props.document?.content_md || !props.focus?.anchor) {
    return { found: false, markdown: props.document?.content_md || '', totalLines: 0, sectionLines: 0 }
  }
  return extractSectionByAnchor(props.document.content_md, props.focus.anchor, headingAnchors.value)
})

const showSectionOnly = computed(() => viewMode.value === 'section' && sectionInfo.value.found)

const renderedMarkdown = computed(() => {
  if (!props.document) return ''
  return showSectionOnly.value ? sectionInfo.value.markdown : props.document.content_md
})

const focusSummary = computed(() => {
  if (!props.focus) return null
  const headingPath = Array.isArray(props.focus.heading_path) ? props.focus.heading_path : []
  const quote = String(props.focus.quote || '').trim()
  const pageNumber = Number(props.focus.page_number) || 0
  if (!headingPath.length && !quote && !pageNumber) return null
  return { headingPath, quote, pageNumber }
})

const snapshot = computed(() => {
  if (!anchorMissing.value || !props.focus) return null
  const { heading_path: headingPath, page_number: pageNumber, quote } = props.focus
  if (!headingPath?.length && !quote) return null
  return { headingPath: headingPath || [], pageNumber: pageNumber || 0, quote: quote || '' }
})

watch(
  () => [props.open, props.document?.document_id, props.focus?.anchor],
  () => {
    viewMode.value = 'section'
    quoteExpanded.value = false
  },
)

watch(
  () => [props.open, props.document?.document_id, props.focus?.anchor, props.loading, viewMode.value],
  async () => {
    if (!props.open) return
    await nextTick()
    locate()
  },
)

function toggleViewMode() {
  viewMode.value = viewMode.value === 'section' ? 'full' : 'section'
}

function locate() {
  anchorMissing.value = false
  const anchor = props.focus?.anchor
  const container = bodyRef.value
  if (!container) return
  if (!anchor) {
    container.scrollTop = 0
    return
  }

  if (showSectionOnly.value) {
    const marked = container.querySelector('.quote-mark')
    if (marked && typeof container.scrollTo === 'function') {
      container.scrollTo({ top: Math.max(0, marked.offsetTop - 24), behavior: 'smooth' })
    } else {
      container.scrollTop = 0
    }
    return
  }

  const target = container.querySelector(`[id="${cssEscape(anchor)}"]`)
  if (!target) {
    // 锚点在当前版本里找不到：保留顶部快照，正文照常显示。
    anchorMissing.value = true
    container.scrollTop = 0
    return
  }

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
          <template v-if="document">
            <span>第 {{ document.document_version }} 版</span>
            <span v-if="focusSummary?.pageNumber" class="reader__badge">P.{{ focusSummary.pageNumber }}</span>
          </template>
          <template v-else>加载中…</template>
        </p>
      </div>
      <div class="reader__head-actions">
        <button
          v-if="document && sectionInfo.found"
          type="button"
          class="reader__toggle"
          @click="toggleViewMode"
        >
          {{ showSectionOnly ? '查看完整讲义' : '仅看当前章节' }}
        </button>
        <button type="button" class="reader__close" aria-label="关闭课件阅读" @click="emit('close')">
          ×
        </button>
      </div>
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

      <!-- 正常定位时展示简洁的章节与命中片段聚焦卡 -->
      <div v-else-if="focusSummary" class="focus-card">
        <div class="focus-card__head">
          <span class="focus-card__tag">{{ showSectionOnly ? '已定位当前章节' : '当前引用位置' }}</span>
          <span v-if="focusSummary.headingPath.length" class="focus-card__path">
            {{ focusSummary.headingPath.join(' › ') }}
          </span>
        </div>
        <p
          v-if="focusSummary.quote"
          class="focus-card__quote"
          :class="{ 'is-expanded': quoteExpanded }"
          @click="quoteExpanded = !quoteExpanded"
        >
          {{ focusSummary.quote }}
        </p>
      </div>

      <div ref="bodyRef" class="reader__body">
        <MarkdownBody
          v-if="document"
          :markdown="renderedMarkdown"
          :heading-anchors="headingAnchors"
          :highlight="focus?.quote || ''"
        />

        <div v-if="document && showSectionOnly" class="reader__foot">
          <span class="reader__foot-hint">当前仅展示本章节（共 {{ sectionInfo.totalLines }} 行中的 {{ sectionInfo.sectionLines }} 行）</span>
          <button type="button" class="reader__foot-btn" @click="toggleViewMode">
            展开完整讲义
          </button>
        </div>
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
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
}

.reader__id {
  min-width: 0;
  flex: 1;
}

.reader__title {
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.reader__sub {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-faint);
}

.reader__badge {
  padding: 0 6px;
  border-radius: 999px;
  background: var(--brand-50);
  color: var(--brand-600);
  font-weight: 600;
}

.reader__head-actions {
  display: flex;
  align-items: center;
  gap: var(--sp-1);
  flex: 0 0 auto;
}

.reader__toggle {
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  color: var(--text-muted);
  font-size: 11px;
  cursor: pointer;
  white-space: nowrap;
}

.reader__toggle:hover {
  border-color: var(--brand-500);
  color: var(--brand-600);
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

.focus-card {
  margin: var(--sp-3) var(--sp-4) 0;
  padding: 8px 10px;
  border-left: 3px solid var(--brand-500);
  border-radius: 4px;
  background: var(--surface-2);
  font-size: 12px;
}

.focus-card__head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.focus-card__tag {
  flex: 0 0 auto;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--brand-50);
  color: var(--brand-600);
  font-size: 11px;
  font-weight: 600;
}

.focus-card__path {
  color: var(--text-muted);
  font-size: 11px;
  line-height: 1.4;
}

.focus-card__quote {
  margin-top: 6px;
  color: var(--text);
  font-size: 12px;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  cursor: pointer;
}

.focus-card__quote.is-expanded {
  display: block;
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

.reader__foot {
  margin-top: var(--sp-5);
  padding-top: var(--sp-3);
  border-top: 1px dashed var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}

.reader__foot-btn {
  flex: 0 0 auto;
  border: none;
  background: none;
  padding: 0;
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.reader__foot-btn:hover {
  text-decoration: underline;
}
</style>
