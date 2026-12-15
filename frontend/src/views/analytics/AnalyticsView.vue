<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

import { analyticsApi } from '@/api'
import { useAuthStore } from '@/stores'
import { formatDateTime } from '@/utils/datetime'
import { fixed2, percent2 as percent } from '@/utils/format'

echarts.use([LineChart, GridComponent, MarkLineComponent, TooltipComponent, CanvasRenderer])

/**
 * 学情分析（learning_analytics）。
 *
 * 版式对齐 2026-12-15 截图：
 * - 顶部三张指标卡；
 * - 左「章节正确率趋势」：全部时间 / 近 30 天 / 近 90 天 + 选章节多选 + 折线图；
 * - 右「优先复习」：累计正确率 < 60% 的章节按正确率升序取前 3。
 *
 * 口径：
 * - `accuracy` 是 0~1 小数；对比率统一展示百分比，空值显示「—」而不是 0%；
 * - 缺失日期不补 0、不连线；
 * - 「优先复习」与章节 chip 的百分比是**累计正确率**（profile.chapters），
 *   时间按钮只筛折线图（trend）。
 */
const auth = useAuthStore()

const profile = ref(null)
const trend = ref(null)
const weaknesses = ref(null)

const loading = ref(true)
const trendLoading = ref(false)
const profileError = ref('')
const trendError = ref('')
const weaknessError = ref('')

/**
 * 学情只允许看本人：student_id 取自登录态，由后端再校验一次。
 * 刷新页面时 restore() 是异步的，user 可能晚于页面挂载才就绪，这里不用 'me' 兜底，
 * 等拿到真实 user_id 后再加载（避免先打一次 403）。
 */
const studentId = computed(() => {
  const id = auth.user?.userId || auth.user?.externalId || auth.user?.id
  return id ? String(id) : ''
})

// ---------------------------------------------------------------- 趋势图 / 章节选择
const WINDOWS = [
  { key: 'all', label: '全部时间', days: 0 },
  { key: '30', label: '近 30 天', days: 30 },
  { key: '90', label: '近 90 天', days: 90 },
]
const activeWindow = ref('all')
const currentDays = () => WINDOWS.find((item) => item.key === activeWindow.value)?.days ?? 0

const chapters = computed(() => profile.value?.chapters ?? [])
const chapterLabel = (item) => item?.chapter_title || '未命名章节'

const CHAPTER_PALETTE = [
  '#f97316',
  '#3b82f6',
  '#10b981',
  '#8b5cf6',
  '#ef4444',
  '#06b6d4',
  '#f59e0b',
]
function colorOf(chapterId) {
  const index = chapters.value.findIndex((item) => item.chapter_id === chapterId)
  return CHAPTER_PALETTE[(index >= 0 ? index : 0) % CHAPTER_PALETTE.length]
}

const selectedChapterIds = ref([])
const selectedChapters = computed(() =>
  chapters.value.filter((item) => selectedChapterIds.value.includes(item.chapter_id)),
)
function removeChapter(chapterId) {
  selectedChapterIds.value = selectedChapterIds.value.filter((id) => id !== chapterId)
}

const pickerOpen = ref(false)
const pickerRef = ref(null)
function onDocumentClick(event) {
  if (pickerRef.value && !pickerRef.value.contains(event.target)) pickerOpen.value = false
}

/** 优先复习：累计正确率严格低于 60%，按正确率升序取前 3。 */
const priorityChapters = computed(() =>
  [...chapters.value]
    .filter((item) => item.accuracy !== null && item.accuracy !== undefined && item.accuracy < 0.6)
    .sort((left, right) => left.accuracy - right.accuracy)
    .slice(0, 3),
)

/**
 * 整体归因：当前后端 weaknesses 未返回 overall，这里用「总体正确率 + 各章节累计正确率」
 * 在前端做确定性汇总，保证只改前端也能展示。
 */
const overallAttribution = computed(() => {
  const accuracy = profile.value?.accuracy
  if (accuracy === null || accuracy === undefined) {
    return { reason: '暂无已判分作答，无法生成整体归因。', actions: [] }
  }
  const weak = [...chapters.value]
    .filter((item) => item.accuracy !== null && item.accuracy !== undefined && item.accuracy < 0.6)
    .sort((left, right) => left.accuracy - right.accuracy)
  const parts = [`整体正确率 ${pct(accuracy)}。`]
  if (!weak.length) {
    parts.push('当前没有低于 60% 的章节，建议保持当前练习节奏。')
    return { reason: parts.join(''), actions: [] }
  }
  const names = weak.map((item) => `「${chapterLabel(item)}」（${pct(item.accuracy)}）`).join('、')
  parts.push(`低于 60% 的章节有 ${weak.length} 个：${names}。`)
  parts.push(`建议优先复习「${chapterLabel(weak[0])}」，先弄懂该章知识点，再重做错题。`)
  const actions = [
    {
      type: 'review',
      target: weak[0].chapter_id,
      description: `复习「${chapterLabel(weak[0])}」的重点并重做该章错题`,
    },
  ]
  if (weak[1]) {
    actions.push({
      type: 'practice',
      target: weak[1].chapter_id,
      description: `针对「${chapterLabel(weak[1])}」再练一组题`,
    })
  }
  return { reason: parts.join(''), actions }
})

// 详情弹窗
const detailChapter = ref(null)
const detailWeakness = computed(
  () =>
    weaknesses.value?.items?.find((item) => item.chapter_id === detailChapter.value?.chapter_id) ||
    null,
)
function openDetail(chapter) {
  detailChapter.value = chapter
}

const chartEl = ref(null)
let chart = null
let resizeObserver = null

/** 百分比（1 位小数，用于章节 chip / 优先复习，对齐截图）。 */
function pct(value) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  return `${(num * 100).toFixed(1)}%`
}

/** 画像展示仍沿用统一 2 位小数（D10），不出现 0% 假装有数据。 */
const accuracyText = computed(() => (loading.value ? '…' : profileError.value ? '—' : percent(profile.value?.accuracy)))
const subjectiveText = computed(() =>
  loading.value ? '…' : profileError.value ? '—' : fixed2(profile.value?.subjective_avg),
)
const lastActive = computed(() =>
  loading.value
    ? '…'
    : profileError.value
      ? '—'
      : formatDateTime(profile.value?.last_active_at) || '暂无记录',
)

function localDateKey(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/** 后端 /trend 目前固定返回最近窗口，时间切换在前端对返回的序列做日期过滤。 */
const windowCutoff = computed(() => {
  const days = currentDays()
  if (!days) return null
  const date = new Date()
  date.setDate(date.getDate() - days)
  return localDateKey(date)
})

const chartSeries = computed(() => {
  const ids = new Set(selectedChapterIds.value)
  const cutoff = windowCutoff.value
  return (trend.value?.series || [])
    .filter((item) => ids.has(item.chapter_id) && Array.isArray(item.points))
    .map((item) => ({
      ...item,
      points: item.points.filter(
        (point) => !cutoff || String(point.stat_date || '') >= cutoff,
      ),
    }))
    .filter((item) =>
      item.points.some((point) => point.accuracy !== null && point.accuracy !== undefined),
    )
})
const hasChartData = computed(() => chartSeries.value.length > 0)

function seriesTitle(item) {
  const profileChapter = chapters.value.find((entry) => entry.chapter_id === item.chapter_id)
  return chapterLabel(profileChapter) !== '未命名章节'
    ? chapterLabel(profileChapter)
    : item.chapter_title || '未命名章节'
}

function buildOption() {
  const series = chartSeries.value.map((item, index) => ({
    name: seriesTitle(item),
    type: 'line',
    smooth: true,
    // 稀疏序列：只画有作答的日期，缺失日期断线，不补 0
    connectNulls: false,
    showSymbol: true,
    symbolSize: (_value, params) => {
      const sample = params?.data?.[2] ?? 1
      return Math.min(12, 5 + Math.sqrt(Number(sample) || 1) * 1.8)
    },
    lineStyle: { width: 2.5, color: colorOf(item.chapter_id) },
    itemStyle: { color: colorOf(item.chapter_id) },
    data: [...item.points]
      .filter((point) => point.accuracy !== null && point.accuracy !== undefined)
      .sort((left, right) => (left.stat_date < right.stat_date ? -1 : 1))
      .map((point) => [point.stat_date, point.accuracy, point.sample]),
    // 60% 参考线只画一次，挂在第一条序列上
    ...(index === 0
      ? {
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: '#f59e0b', type: 'dashed', width: 1 },
            label: {
              show: true,
              formatter: '60%',
              position: 'insideEndTop',
              color: '#f59e0b',
              fontSize: 11,
            },
            data: [{ yAxis: 0.6 }],
          },
        }
      : {}),
  }))

  return {
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const list = Array.isArray(params) ? params : [params]
        if (!list.length) return ''
        const head = list[0]?.axisValueLabel || list[0]?.name || ''
        const rows = list.map((item) => {
          const sample = item.data?.[2]
          const acc = item.data?.[1]
          return `${item.marker}${item.seriesName}：${pct(acc)}<br/>　作答 ${sample ?? '—'} 题`
        })
        return [head, ...rows].join('<br/>')
      },
    },
    grid: { left: 48, right: 20, top: 18, bottom: 36 },
    xAxis: {
      type: 'time',
      axisLabel: {
        color: '#94a3b8',
        formatter: (value) => {
          const date = new Date(Number(value))
          if (Number.isNaN(date.getTime())) return ''
          const month = String(date.getMonth() + 1).padStart(2, '0')
          const day = String(date.getDate()).padStart(2, '0')
          return `${month}/${day}`
        },
      },
      axisLine: { lineStyle: { color: 'rgba(148,163,184,.35)' } },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 1,
      axisLabel: { color: '#94a3b8', formatter: (value) => `${Math.round(value * 100)}%` },
      splitLine: { lineStyle: { type: 'dashed', color: 'rgba(148,163,184,.28)' } },
    },
    series,
  }
}

function ensureChart() {
  if (!chartEl.value) return
  // 隐藏 / 无布局环境（jsdom）不初始化，避免宽高为 0 或 canvas 不可用时报错
  if (!chartEl.value.clientWidth) return
  if (!chart) chart = echarts.init(chartEl.value)
}

function renderChart() {
  if (!chartEl.value || !chartEl.value.clientWidth) return
  ensureChart()
  chart?.setOption(buildOption(), true)
}

async function switchWindow(key) {
  if (activeWindow.value === key) return
  activeWindow.value = key
  await nextTick()
  renderChart()
}

async function load() {
  if (!studentId.value) {
    // 登录态恢复中：等 user_id 到位后再加载
    loading.value = true
    return
  }
  loading.value = true
  profileError.value = ''
  trendError.value = ''
  weaknessError.value = ''

  const [profileResult, trendResult, weaknessResult] = await Promise.allSettled([
    analyticsApi.profile(studentId.value),
    analyticsApi.trend(studentId.value),
    analyticsApi.weaknesses(studentId.value),
  ])

  if (profileResult.status === 'fulfilled') profile.value = profileResult.value
  else profileError.value = profileResult.reason?.message || '画像加载失败'

  if (trendResult.status === 'fulfilled') trend.value = trendResult.value
  else trendError.value = trendResult.reason?.message || '趋势加载失败'

  if (weaknessResult.status === 'fulfilled') weaknesses.value = weaknessResult.value
  else weaknessError.value = weaknessResult.reason?.message || '薄弱点加载失败'

  // 默认选前 3 个章节（截图是「选章节 3/5」的呈现方式）
  selectedChapterIds.value = (profile.value?.chapters || [])
    .slice(0, 3)
    .map((item) => item.chapter_id)

  loading.value = false
  await nextTick()
  renderChart()
}

watch(
  selectedChapterIds,
  () => nextTick().then(renderChart),
  { deep: true },
)

// 登录态恢复后 user_id 才可用，此时再加载学情
watch(studentId, (id, previous) => {
  if (id && id !== previous) load()
})

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  if (chartEl.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(chartEl.value)
  }
  if (studentId.value) load()
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <section class="page analytics">
    <header class="head">
      <div>
        <h1 class="head__title">学情分析</h1>
        <p class="head__desc">基于你的练习与考试作答统计，没有数据时不会用 0% 填充。</p>
      </div>
      <RouterLink class="btn btn--ghost" to="/practice/history">去练习记录</RouterLink>
    </header>

    <!-- 画像指标 -->
    <section class="grid">
      <article class="card">
        <p class="card__label">总体正确率</p>
        <p class="card__value">{{ accuracyText }}</p>
        <p class="card__hint">客观题作答统计</p>
      </article>
      <article class="card">
        <p class="card__label">主观题平均分</p>
        <p class="card__value">{{ subjectiveText }}</p>
        <p class="card__hint">满分 10 分制</p>
      </article>
      <article class="card">
        <p class="card__label">最近活跃</p>
        <p class="card__value card__value--sm">{{ lastActive }}</p>
        <p class="card__hint">最后一次作答时间</p>
      </article>
    </section>
    <p v-if="profileError" class="alert" role="alert">{{ profileError }}</p>

    <div class="analysis-grid">
      <!-- 左：章节正确率趋势 -->
      <section class="panel trend-panel">
        <div class="trend-head">
          <h2 class="panel__title">章节正确率趋势</h2>
          <div class="trend-controls">
            <div class="seg">
              <button
                v-for="item in WINDOWS"
                :key="item.key"
                type="button"
                :class="{ active: activeWindow === item.key }"
                @click="switchWindow(item.key)"
              >
                {{ item.label }}
              </button>
            </div>
            <div ref="pickerRef" class="picker-wrap">
              <button type="button" class="chapter-picker" @click="pickerOpen = !pickerOpen">
                选章节
                <span class="picker-count">{{ selectedChapterIds.length }}/{{ chapters.length }}</span>
              </button>
              <div v-if="pickerOpen" class="picker-panel">
                <p v-if="!chapters.length" class="picker-empty">暂无章节数据</p>
                <template v-else>
                  <label
                    v-for="item in chapters"
                    :key="item.chapter_id"
                    class="picker-option"
                  >
                    <input
                      v-model="selectedChapterIds"
                      type="checkbox"
                      :value="item.chapter_id"
                    />
                    <span class="opt-name">{{ chapterLabel(item) }}</span>
                    <span class="opt-rate">{{ pct(item.accuracy) }}</span>
                  </label>
                </template>
              </div>
            </div>
          </div>
        </div>

        <div v-if="selectedChapters.length" class="chapter-chips">
          <button
            v-for="item in selectedChapters"
            :key="item.chapter_id"
            type="button"
            class="chip"
            title="点击移除该章节"
            @click="removeChapter(item.chapter_id)"
          >
            <span class="chip-dot" :style="{ background: colorOf(item.chapter_id) }" />
            <span class="chip-name">{{ chapterLabel(item) }}</span>
            <span class="chip-rate">{{ pct(item.accuracy) }}</span>
            <span class="chip-x">×</span>
          </button>
        </div>

        <p v-if="trendError" class="alert" role="alert">{{ trendError }}</p>
        <p v-else-if="trendLoading" class="state">正在加载趋势…</p>
        <p v-else-if="!hasChartData" class="state">
          {{
            loading
              ? '正在加载趋势…'
              : '暂无趋势数据，完成一次练习或考试后这里会出现趋势。'
          }}
        </p>
        <div v-show="hasChartData" ref="chartEl" class="chart" />
        <p class="footnote">
          只返回有作答的日期，缺失日期不补 0；点的大小代表当天作答量；虚线为 60% 参考线。
        </p>
      </section>

      <!-- 右：优先复习 -->
      <section class="panel review-panel">
        <div class="review-head">
          <h2 class="panel__title">优先复习</h2>
          <span class="review-sub">累计正确率低于 60%</span>
        </div>
        <p v-if="weaknessError" class="alert" role="alert">{{ weaknessError }}</p>
        <p v-else-if="loading" class="state">正在加载…</p>
        <p v-else-if="!priorityChapters.length" class="state">
          暂无需要优先复习的章节。
        </p>
        <template v-else>
          <div
            v-for="(item, index) in priorityChapters"
            :key="item.chapter_id"
            class="review-item"
          >
            <div class="review-top">
              <span class="rank">{{ index + 1 }}</span>
              <span class="review-name">{{ chapterLabel(item) }}</span>
              <span class="review-rate">{{ pct(item.accuracy) }}</span>
            </div>
            <div class="bar">
              <div
                class="bar-fill"
                :style="{ width: `${Math.round((item.accuracy || 0) * 100)}%` }"
              />
            </div>
            <div class="review-actions">
              <button type="button" class="link-btn" @click="openDetail(item)">查看详情 →</button>
            </div>
          </div>
        </template>
      </section>
    </div>

    <!-- 整体归因 -->
    <section class="panel overall-card">
      <div class="overall-head">
        <h2 class="panel__title">整体归因</h2>
        <span class="overall-sub">综合全部已判分作答与薄弱章节</span>
      </div>
      <p class="overall-reason">{{ overallAttribution.reason }}</p>
      <div v-if="overallAttribution.actions.length" class="overall-actions">
        <RouterLink
          v-for="action in overallAttribution.actions"
          :key="`${action.type}-${action.target}`"
          class="btn btn--ghost overall-action"
          :to="action.type === 'practice' ? '/practice/start' : '/practice/history'"
        >
          {{ action.description }}
        </RouterLink>
      </div>
    </section>

    <!-- 章节详情弹窗 -->
    <div v-if="detailChapter" class="modal-mask" @click.self="detailChapter = null">
      <div class="modal-card" role="dialog" aria-modal="true">
        <div class="modal-head">
          <h3>{{ chapterLabel(detailChapter) }}</h3>
          <button type="button" class="modal-close" aria-label="关闭" @click="detailChapter = null">
            ×
          </button>
        </div>
        <div class="detail-grid">
          <div class="detail-metric">
            <span>累计正确率</span>
            <strong>{{ pct(detailChapter.accuracy) }}</strong>
          </div>
          <div class="detail-metric">
            <span>已判分 / 答对</span>
            <strong>{{ detailChapter.judged_correct }} / {{ detailChapter.judged_total }}</strong>
          </div>
        </div>
        <template v-if="detailWeakness">
          <div class="detail-label">
            归因（{{ detailWeakness.source === 'llm' ? '模型生成' : '模板兜底' }}）
          </div>
          <p class="detail-reason">{{ detailWeakness.reason }}</p>
          <div v-if="detailWeakness.wrong_questions?.length" class="detail-block">
            <div class="detail-label">错题题干</div>
            <ul class="detail-list">
              <li v-for="(stem, idx) in detailWeakness.wrong_questions" :key="idx">
                {{ stem }}
              </li>
            </ul>
          </div>
          <div v-if="detailWeakness.actions?.length" class="detail-actions">
            <RouterLink
              v-for="action in detailWeakness.actions"
              :key="`${action.type}-${action.target}`"
              class="btn btn--ghost detail-action"
              :to="action.type === 'practice' ? '/practice/start' : '/practice/history'"
            >
              {{ action.description }}
            </RouterLink>
          </div>
        </template>
        <p v-else class="state">该章节暂未列入薄弱点归因（加权掌握度口径）。</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.analytics {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
}
.head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-4);
  flex-wrap: wrap;
}
.head__title {
  font-size: 22px;
  font-weight: 700;
}
.head__desc {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--sp-3);
}
.card {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.card__label {
  font-size: 12px;
  color: var(--text-muted);
}
.card__value {
  margin-top: var(--sp-1);
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}
.card__value--sm {
  font-size: 16px;
  font-weight: 600;
}
.card__hint {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-faint);
}
.alert {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 13px;
}
.state {
  padding: var(--sp-3) 0;
  font-size: 13px;
  color: var(--text-muted);
}
.analysis-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(280px, 1fr);
  gap: var(--sp-4);
  align-items: start;
}
.panel {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.panel__title {
  font-size: 17px;
  font-weight: 700;
}
.trend-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-3);
  flex-wrap: wrap;
}
.trend-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.seg {
  display: inline-flex;
  background: var(--surface-3);
  border-radius: 12px;
  padding: 3px;
  gap: 2px;
}
.seg button {
  border: none;
  background: transparent;
  padding: 6px 12px;
  border-radius: 9px;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
}
.seg button.active {
  background: var(--surface);
  color: var(--text);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}
.picker-wrap {
  position: relative;
}
.chapter-picker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  border-radius: 12px;
  padding: 8px 12px;
  font-size: 13px;
  cursor: pointer;
}
.chapter-picker:hover {
  border-color: var(--brand-500);
}
.picker-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 30px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--brand-100);
  color: var(--brand-700);
  font-weight: 600;
  font-size: 12px;
}
.picker-panel {
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  z-index: 20;
  width: 300px;
  max-height: 300px;
  overflow: auto;
  padding: 8px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  box-shadow: var(--shadow-md);
}
.picker-empty {
  padding: 12px;
  font-size: 13px;
  color: var(--text-muted);
}
.picker-option {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 6px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
}
.picker-option:hover {
  background: var(--surface-3);
}
.opt-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.opt-rate {
  color: var(--text-muted);
  font-size: 12px;
}
.chapter-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 14px 0 8px;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 10px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  font-size: 13px;
}
.chip:hover {
  border-color: var(--brand-500);
}
.chip-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;
}
.chip-name {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chip-rate {
  color: var(--text-muted);
}
.chip-x {
  color: var(--text-faint);
}
.chart {
  height: 330px;
  width: 100%;
}
.footnote {
  margin: 8px 0 0;
  font-size: 12px;
  color: var(--text-muted);
}
.review-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}
.review-sub {
  font-size: 12px;
  color: var(--text-muted);
}
.review-item {
  padding: 12px 0;
  border-bottom: 1px dashed var(--border);
}
.review-item:last-child {
  border-bottom: none;
}
.review-top {
  display: flex;
  align-items: center;
  gap: 10px;
}
.rank {
  width: 24px;
  height: 24px;
  border-radius: 8px;
  background: rgba(249, 115, 22, 0.14);
  color: #f97316;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  flex: none;
}
.review-name {
  flex: 1;
  min-width: 0;
  font-weight: 600;
  color: var(--text);
  overflow-wrap: anywhere;
}
.review-rate {
  color: #f97316;
  font-weight: 700;
  flex: none;
}
.bar {
  height: 6px;
  background: var(--surface-3);
  border-radius: 999px;
  margin: 9px 0 10px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #fb923c, #f97316);
}
.review-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.link-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 13px;
  padding: 0;
}
.link-btn:hover {
  color: var(--text);
}
.overall-card {
  margin-top: var(--sp-1);
}
.overall-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}
.overall-sub {
  font-size: 12px;
  color: var(--text-muted);
}
.overall-reason {
  margin: 0;
  font-size: 14px;
  line-height: 1.75;
  color: var(--text);
}
.overall-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.overall-action {
  font-size: 13px;
}
.modal-mask {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(15, 23, 42, 0.45);
}
.modal-card {
  width: min(560px, 100%);
  max-height: 85vh;
  overflow: auto;
  padding: 20px;
  border-radius: 16px;
  background: var(--surface);
  box-shadow: var(--shadow-lg);
}
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.modal-head h3 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  overflow-wrap: anywhere;
}
.modal-close {
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 24px;
  line-height: 1;
  cursor: pointer;
}
.detail-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}
.detail-metric {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.detail-metric span {
  font-size: 12px;
  color: var(--text-muted);
}
.detail-metric strong {
  font-size: 20px;
  color: var(--text);
}
.detail-block {
  margin-top: 12px;
}
.detail-label {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 6px;
}
.detail-reason {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
  color: var(--text);
}
.detail-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-muted);
}
.detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.detail-action {
  font-size: 13px;
}
@media (max-width: 1100px) {
  .analysis-grid {
    grid-template-columns: 1fr;
  }
}
</style>
