<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { analyticsApi } from '@/api'
import echarts from '@/utils/echarts'
import {
  dateKey,
  errorMessage,
  formatFixed,
  formatPercent,
  formatShortDate,
  formatTime,
} from '@/utils/format'

const FORBIDDEN_MESSAGE = '无权查看该学员学情：需要权限码 admin:student:read'
const CHART_COLORS = [
  '#5b6cff',
  '#f2994a',
  '#16a34a',
  '#9b51e0',
  '#dc2626',
  '#2d9cdb',
  '#d97706',
  '#0891b2',
]

const studentId = ref('')
const queriedId = ref('')
const searched = ref(false)
const loading = ref(false)
const forbidden = ref(false)

const profile = ref(null)
const trend = ref(null)
const weaknesses = ref(null)
const profileError = ref('')
const trendError = ref('')
const weaknessError = ref('')

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null

const weaknessItems = computed(() => weaknesses.value?.items || [])
const chartModel = computed(() => normalizeTrend(trend.value))
const hasTrendData = computed(() => chartModel.value.series.length > 0)

// ---------------------------------------------------------------- 查询
async function query() {
  if (loading.value) return
  const targetId = studentId.value.trim()
  if (!targetId) {
    ElMessage.warning('请输入学员 ID')
    return
  }

  loading.value = true
  searched.value = true
  queriedId.value = targetId
  forbidden.value = false
  profile.value = null
  trend.value = null
  weaknesses.value = null
  profileError.value = ''
  trendError.value = ''
  weaknessError.value = ''

  try {
    const results = await Promise.allSettled([
      analyticsApi.profile(targetId),
      analyticsApi.trend(targetId),
      analyticsApi.weaknesses(targetId),
    ])
    const [profileResult, trendResult, weaknessResult] = results

    // 任一接口返回 403 都说明当前账号没有学情读取权限
    const denied = results.some(
      (result) => result.status === 'rejected' && result.reason?.status === 403,
    )
    if (denied) {
      forbidden.value = true
      ElMessage.error(FORBIDDEN_MESSAGE)
      return
    }

    if (profileResult.status === 'fulfilled') profile.value = profileResult.value
    else profileError.value = errorMessage(profileResult.reason, '学习画像加载失败')

    if (trendResult.status === 'fulfilled') trend.value = trendResult.value
    else trendError.value = errorMessage(trendResult.reason, '掌握度趋势加载失败')

    if (weaknessResult.status === 'fulfilled') weaknesses.value = weaknessResult.value
    else weaknessError.value = errorMessage(weaknessResult.reason, '薄弱点加载失败')

    const firstFailure = results.find((result) => result.status === 'rejected')
    if (firstFailure) {
      ElMessage.error(errorMessage(firstFailure.reason, '学情数据加载失败'))
    }
  } finally {
    loading.value = false
  }
}

// ---------------------------------------------------------------- 展示辅助
function chapterLabel(chapterId, chapterTitle) {
  return chapterTitle || `章节 ${chapterId || '未知'}`
}

function sourceLabel(source) {
  return source === 'llm' ? '模型生成' : '模板兜底'
}

function sourceTagType(source) {
  return source === 'llm' ? 'success' : 'info'
}

function actionLabel(type) {
  if (type === 'practice') return '再练题'
  if (type === 'review') return '复习'
  return type || '—'
}

// ---------------------------------------------------------------- 趋势数据
function normalizeDateText(value) {
  return value ? String(value).slice(0, 10) : ''
}

function parseLocalDay(dateText) {
  const date = new Date(`${dateText}T00:00:00`)
  return Number.isNaN(date.getTime()) ? null : date
}

/** 兼容旧响应：后端未返回 series 时，按 chapter_id 把扁平 points 分组。 */
function groupPoints(points) {
  const grouped = new Map()
  for (const point of points || []) {
    const chapterId = String(point?.chapter_id ?? '')
    const statDate = normalizeDateText(point?.stat_date)
    if (!chapterId || !statDate) continue
    if (!grouped.has(chapterId)) {
      grouped.set(chapterId, {
        chapter_id: chapterId,
        chapter_title: point.chapter_title || '',
        points: [],
      })
    }
    grouped.get(chapterId).points.push({ ...point, stat_date: statDate })
  }
  return [...grouped.values()]
}

/**
 * 生成横轴日期：后端 dates 只包含有作答的日期，这里补齐首尾之间的自然日。
 * 没有补出来的空档不会被 connectNulls:false 断开（两端会直接连线）。
 */
function buildAxisDates(rawDates, series) {
  const collected = new Set()
  for (const date of rawDates) {
    const text = normalizeDateText(date)
    if (text) collected.add(text)
  }
  for (const chapter of series) {
    for (const point of chapter.points) collected.add(point.stat_date)
  }
  const sorted = [...collected].sort()
  if (sorted.length < 2) return sorted

  const start = parseLocalDay(sorted[0])
  const end = parseLocalDay(sorted[sorted.length - 1])
  if (!start || !end || start.getTime() > end.getTime()) return sorted

  const filled = []
  const cursor = new Date(start.getTime())
  while (cursor.getTime() <= end.getTime()) {
    filled.push(dateKey(cursor))
    cursor.setDate(cursor.getDate() + 1)
  }
  return filled.length ? filled : sorted
}

function normalizeTrend(trendData) {
  if (!trendData) return { dates: [], series: [] }
  const chapters =
    Array.isArray(trendData.series) && trendData.series.length
      ? trendData.series
      : groupPoints(trendData.points || [])
  const series = chapters
    .map((chapter) => ({
      chapter_id: String(chapter.chapter_id ?? ''),
      chapter_title: chapter.chapter_title || '',
      points: (chapter.points || [])
        .filter(
          (point) =>
            point &&
            point.stat_date &&
            point.accuracy !== null &&
            point.accuracy !== undefined,
        )
        .map((point) => ({
          stat_date: normalizeDateText(point.stat_date),
          accuracy: Number(point.accuracy),
          sample: Number(point.sample) || 0,
        }))
        .filter((point) => point.stat_date && Number.isFinite(point.accuracy)),
    }))
    .filter((chapter) => chapter.points.length)

  if (!series.length) return { dates: [], series: [] }
  return { dates: buildAxisDates(trendData.dates || [], series), series }
}

// ---------------------------------------------------------------- 图表
function toChartTime(dateText) {
  const date = parseLocalDay(dateText)
  return date ? date.getTime() : dateText
}

function markerSize(sample) {
  const count = Number(sample) || 0
  if (count <= 0) return 6
  return Math.min(16, 5 + Math.sqrt(count) * 2)
}

function cssColor(name, fallback) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name)
  return value.trim() || fallback
}

function escapeHtml(value) {
  const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
  return String(value ?? '').replace(/[&<>"']/g, (char) => entities[char])
}

function formatTooltip(params) {
  const items = Array.isArray(params) ? params : [params]
  const visible = items.filter((item) => {
    if (!Array.isArray(item.value)) return false
    const accuracy = item.value[1]
    return accuracy !== null && accuracy !== undefined && Number.isFinite(Number(accuracy))
  })
  if (!visible.length) return ''
  const header = escapeHtml(dateKey(new Date(visible[0].value[0])))
  const rows = visible.map((item) => {
    const accuracy = Number(item.value[1]).toFixed(1)
    const sample = item.value[2] ?? 0
    return `${item.marker}${escapeHtml(item.seriesName)}：正确率 ${accuracy}% · 作答样本 ${sample} 题`
  })
  return [header, ...rows].join('<br/>')
}

function buildSeries(chapter, dates) {
  const pointsByDate = new Map(chapter.points.map((point) => [point.stat_date, point]))
  return {
    name: chapterLabel(chapter.chapter_id, chapter.chapter_title),
    type: 'line',
    connectNulls: false,
    showSymbol: true,
    symbol: 'circle',
    symbolSize: (value, params) => markerSize(params?.data?.sample ?? value?.[2]),
    lineStyle: { width: 2 },
    emphasis: { focus: 'series' },
    data: dates.map((date) => {
      const point = pointsByDate.get(date)
      if (!point) return { value: [toChartTime(date), null, 0], sample: 0 }
      return {
        value: [toChartTime(date), Math.round(point.accuracy * 1000) / 10, point.sample],
        sample: point.sample,
      }
    }),
  }
}

function buildChartOption(model) {
  const muted = cssColor('--muted', '#64748b')
  const border = cssColor('--border', '#e2e8f0')
  return {
    color: CHART_COLORS,
    tooltip: { trigger: 'axis', formatter: formatTooltip },
    legend: { type: 'scroll', top: 0, textStyle: { color: muted, fontSize: 12 } },
    grid: { left: 48, right: 24, top: 44, bottom: 32 },
    xAxis: {
      type: 'time',
      boundaryGap: false,
      axisLine: { lineStyle: { color: border } },
      axisTick: { show: false },
      axisLabel: {
        color: muted,
        fontSize: 11,
        formatter: (value) => formatShortDate(value),
      },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: muted, fontSize: 11, formatter: '{value}%' },
      splitLine: { lineStyle: { color: border, type: 'dashed', opacity: 0.6 } },
    },
    series: model.series.map((chapter) => buildSeries(chapter, model.dates)),
  }
}

function ensureChart() {
  if (!chartRef.value) return null
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => chartInstance?.resize())
      resizeObserver.observe(chartRef.value)
    }
  }
  return chartInstance
}

function disposeChart() {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
}

function handleWindowResize() {
  chartInstance?.resize()
}

async function renderChart() {
  if (!chartModel.value.series.length) {
    disposeChart()
    return
  }
  await nextTick()
  const model = chartModel.value
  if (!model.series.length) {
    disposeChart()
    return
  }
  const instance = ensureChart()
  if (!instance) return
  instance.setOption(buildChartOption(model), true)
  instance.resize()
}

watch(chartModel, () => renderChart(), { flush: 'post' })

onMounted(() => {
  window.addEventListener('resize', handleWindowResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleWindowResize)
  disposeChart()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h2>学情分析</h2>
        <p>按学员 ID 查看学习画像、薄弱点归因与掌握度趋势（只读）。</p>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="studentId"
          class="filter-item wide"
          placeholder="学员 ID（可在「用户管理」复制）"
          clearable
          @keyup.enter="query"
        />
        <el-button type="primary" :loading="loading" @click="query">查询</el-button>
        <div class="spacer" />
        <span class="hint">需要权限码 admin:student:read</span>
      </div>
    </div>

    <el-alert
      v-if="forbidden"
      :title="FORBIDDEN_MESSAGE"
      type="error"
      :closable="false"
      show-icon
    />

    <div v-else-if="!searched" class="card">
      <div class="empty-state">
        输入学员 ID 并查询，查看该学员的学习画像、薄弱点与掌握度趋势。
      </div>
    </div>

    <template v-else>
      <div v-loading="loading" class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">学习画像</h3>
            <p class="card-subtitle">仅统计已判分且有对错结果的作答</p>
          </div>
          <span class="hint">学员 ID：<span class="mono">{{ queriedId }}</span></span>
        </div>
        <div v-if="profileError" class="empty-state">{{ profileError }}</div>
        <div v-else class="metric-grid">
          <div class="metric">
            <span class="metric-label">整体正确率</span>
            <strong class="metric-value">{{ formatPercent(profile?.accuracy, 1) }}</strong>
            <span class="metric-hint">空值表示暂无有效作答</span>
          </div>
          <div class="metric">
            <span class="metric-label">主观题平均分</span>
            <strong class="metric-value">{{ formatFixed(profile?.subjective_avg, 1) }}</strong>
            <span class="metric-hint">论述题 / 场景题已评分部分</span>
          </div>
          <div class="metric">
            <span class="metric-label">最近活跃</span>
            <strong class="metric-value metric-value-small">
              {{ formatTime(profile?.last_active_at) }}
            </strong>
            <span class="metric-hint">最后一次作答时间</span>
          </div>
        </div>
      </div>

      <div v-loading="loading" class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">薄弱点与建议</h3>
            <p class="card-subtitle">加权正确率低于阈值的章节，最多 3 条</p>
          </div>
        </div>
        <div v-if="weaknessError" class="empty-state">{{ weaknessError }}</div>
        <div v-else-if="!weaknessItems.length" class="empty-state">暂无薄弱点数据</div>
        <div v-else class="weak-list">
          <div v-for="item in weaknessItems" :key="item.chapter_id" class="weak-item">
            <div class="weak-head">
              <strong class="weak-title">
                {{ chapterLabel(item.chapter_id, item.chapter_title) }}
              </strong>
              <span class="weak-accuracy">{{ formatPercent(item.accuracy, 1) }}</span>
              <el-tag size="small" :type="sourceTagType(item.source)" effect="plain">
                {{ sourceLabel(item.source) }}
              </el-tag>
            </div>
            <p class="weak-reason">{{ item.reason }}</p>
            <div v-if="item.actions?.length" class="tag-row weak-actions">
              <el-tag
                v-for="action in item.actions"
                :key="`${action.type}-${action.target}`"
                size="small"
                type="warning"
                effect="plain"
                :title="action.description"
              >
                {{ actionLabel(action.type) }}
              </el-tag>
            </div>
            <div v-if="item.wrong_questions?.length" class="wrong-block">
              <span class="wrong-label">错题摘要</span>
              <ul class="wrong-list">
                <li v-for="(question, index) in item.wrong_questions" :key="index">
                  {{ question }}
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>

      <div v-loading="loading" class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">掌握度趋势</h3>
            <p class="card-subtitle">缺失日期不连线；圆点大小表示当日作答样本量</p>
          </div>
        </div>
        <div v-if="trendError" class="empty-state">{{ trendError }}</div>
        <template v-else>
          <div v-show="hasTrendData" ref="chartRef" class="chart" />
          <div v-if="!hasTrendData" class="empty-state">
            {{ loading ? '加载中…' : '暂无趋势数据' }}
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<style scoped>
.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.metric {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel-2);
}

.metric-label {
  color: var(--muted);
  font-size: 12px;
}

.metric-value {
  color: var(--text);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.2;
}

.metric-value-small {
  font-size: 15px;
  line-height: 1.6;
}

.metric-hint {
  color: var(--muted);
  font-size: 11px;
}

.weak-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.weak-item {
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel-2);
}

.weak-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.weak-title {
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
}

.weak-accuracy {
  color: var(--danger);
  font-size: 13px;
  font-weight: 600;
}

.weak-reason {
  margin: 8px 0 0;
  color: var(--text-2);
  font-size: 13px;
  line-height: 1.7;
}

.weak-actions {
  margin-top: 10px;
}

.wrong-block {
  margin-top: 10px;
}

.wrong-label {
  color: var(--muted);
  font-size: 12px;
}

.wrong-list {
  margin: 6px 0 0;
  padding-left: 18px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}

@media (max-width: 1100px) {
  .metric-grid {
    grid-template-columns: 1fr;
  }
}
</style>
