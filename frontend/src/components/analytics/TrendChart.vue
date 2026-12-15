<script setup>
import { computed } from 'vue'

/**
 * 掌握度趋势图（断点折线图 · 纯 SVG，不引图表库）。
 *
 * 对应缺陷 D12 / D13：
 * 1. **一个章节一条线**：按 `series` 分组渲染，每章节独立颜色 + 图例；
 * 2. **缺日期必须断开**：同一章节里相邻两点相隔超过 1 天就断开，不画跨空档直线
 *    （等价于 ECharts 的 `connectNulls: false`）；
 * 3. **圆点大小 = 样本量**：做 1 题和做 20 题不该看起来一样可信。
 *
 * 后端只返回「有作答的日期」，缺失日期既不补 0 也不补 null——断开由本组件完成。
 */
const props = defineProps({
  series: { type: Array, default: () => [] },
  dates: { type: Array, default: () => [] },
  /** 兼容旧调用：只给扁平 points 时按 chapter_id 就地分组。 */
  points: { type: Array, default: () => [] },
  /** 可选参考线（0~1），如 0.6 显示 60% 虚线；不传则不画。 */
  threshold: { type: Number, default: null },
})

const WIDTH = 680
const HEIGHT = 240
const PAD = { top: 16, right: 16, bottom: 34, left: 40 }
const DAY_MS = 24 * 60 * 60 * 1000

/** 章节配色：同一章节在所有图表里保持同色。 */
const PALETTE = ['#4f6ef7', '#f2994a', '#27ae60', '#9b51e0', '#eb5757', '#2d9cdb', '#6b7280']

const normalized = computed(() => {
  const source = props.series?.length ? props.series : groupPoints(props.points)
  return source
    .map((item, index) => ({
      chapter_id: String(item.chapter_id ?? ''),
      label: item.chapter_title || '未命名章节',
      color: PALETTE[index % PALETTE.length],
      points: (item.points || [])
        .filter((point) => point.stat_date && point.accuracy !== null && point.accuracy !== undefined)
        .map((point) => ({ ...point, time: Date.parse(`${point.stat_date}T00:00:00Z`) }))
        .filter((point) => Number.isFinite(point.time))
        .sort((left, right) => left.time - right.time),
    }))
    .filter((item) => item.points.length)
})

const domain = computed(() => {
  const times = []
  for (const item of normalized.value) for (const point of item.points) times.push(point.time)
  if (!times.length) return { min: 0, max: 1 }
  const min = Math.min(...times)
  const max = Math.max(...times)
  return { min, max: max === min ? min + DAY_MS : max }
})

const innerWidth = computed(() => WIDTH - PAD.left - PAD.right)
const innerHeight = computed(() => HEIGHT - PAD.top - PAD.bottom)

function xOf(time) {
  const { min, max } = domain.value
  return PAD.left + ((time - min) / (max - min)) * innerWidth.value
}

function yOf(accuracy) {
  const value = Math.min(1, Math.max(0, Number(accuracy) || 0))
  return PAD.top + (1 - value) * innerHeight.value
}

function radiusOf(sample) {
  const count = Number(sample) || 0
  return Math.min(8, 3 + Math.sqrt(count) * 0.9)
}

/** 每个章节按日期断成若干段；段内才画折线。 */
const lines = computed(() =>
  normalized.value.map((item) => {
    const segments = []
    let current = []
    for (const point of item.points) {
      const previous = current.at(-1)
      if (previous) {
        const gapDays = Math.round((point.time - previous.time) / DAY_MS)
        if (gapDays > 1) {
          segments.push(current)
          current = []
        }
      }
      current.push(point)
    }
    if (current.length) segments.push(current)

    return {
      chapter_id: item.chapter_id,
      label: item.label,
      color: item.color,
      polylines: segments
        .filter((segment) => segment.length > 1)
        .map((segment) =>
          segment
            .map((point) => `${xOf(point.time).toFixed(1)},${yOf(point.accuracy).toFixed(1)}`)
            .join(' '),
        ),
      markers: item.points.map((point) => ({
        key: `${item.chapter_id}-${point.stat_date}`,
        x: xOf(point.time),
        y: yOf(point.accuracy),
        r: radiusOf(point.sample),
        accuracy: point.accuracy,
        sample: point.sample,
        stat_date: point.stat_date,
      })),
    }
  }),
)

const yTicks = [0, 0.5, 1].map((value) => ({
  value,
  y: yOf(value),
  label: `${Math.round(value * 100)}%`,
}))

const thresholdY = computed(() =>
  props.threshold === null || props.threshold === undefined ? null : yOf(props.threshold),
)

/** x 轴只标首、中、尾，避免密集日期互相压字。 */
const xTicks = computed(() => {
  const days = props.dates?.length
    ? [...props.dates].sort()
    : [...new Set(normalized.value.flatMap((item) => item.points.map((point) => point.stat_date)))].sort()
  if (!days.length) return []
  const times = days.map((day) => Date.parse(`${day}T00:00:00Z`)).filter((time) => Number.isFinite(time))
  if (!times.length) return []
  const indexes = [...new Set([0, Math.floor((days.length - 1) / 2), days.length - 1])]
  return indexes
    .filter((index) => days[index])
    .map((index) => ({
      x: xOf(Date.parse(`${days[index]}T00:00:00Z`)),
      label: days[index].slice(5),
    }))
})

function groupPoints(points) {
  const grouped = new Map()
  for (const point of points || []) {
    const chapterId = String(point.chapter_id ?? '')
    if (!chapterId) continue
    if (!grouped.has(chapterId)) grouped.set(chapterId, { chapter_id: chapterId, chapter_title: point.chapter_title, points: [] })
    grouped.get(chapterId).points.push(point)
  }
  return [...grouped.values()]
}
</script>

<template>
  <div class="chart">
    <svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" role="img" aria-label="掌握度趋势图（按章节分组、缺失日期断开）">
      <!-- 纵轴网格 -->
      <g class="axis">
        <line
          v-for="tick in yTicks"
          :key="tick.value"
          :x1="PAD.left"
          :x2="WIDTH - PAD.right"
          :y1="tick.y"
          :y2="tick.y"
          class="grid"
        />
        <text
          v-for="tick in yTicks"
          :key="`label-${tick.value}`"
          :x="PAD.left - 8"
          :y="tick.y + 4"
          class="axis-text"
          text-anchor="end"
        >
          {{ tick.label }}
        </text>
      </g>

      <!-- 可选参考线（如 60%） -->
      <g v-if="thresholdY !== null" class="threshold-group">
        <line
          :x1="PAD.left"
          :x2="WIDTH - PAD.right"
          :y1="thresholdY"
          :y2="thresholdY"
          class="threshold"
        />
        <text
          :x="WIDTH - PAD.right - 4"
          :y="thresholdY - 4"
          class="threshold-label"
          text-anchor="end"
        >
          {{ Math.round(threshold * 100) }}%
        </text>
      </g>

      <!-- 一个章节一组：断开的折线 + 样本量决定大小的圆点 -->
      <g v-for="line in lines" :key="line.chapter_id">
        <polyline
          v-for="(path, index) in line.polylines"
          :key="`${line.chapter_id}-line-${index}`"
          :points="path"
          class="line"
          :stroke="line.color"
          fill="none"
        />
        <circle
          v-for="marker in line.markers"
          :key="marker.key"
          :cx="marker.x"
          :cy="marker.y"
          :r="marker.r"
          :fill="line.color"
          class="dot"
        >
          <title>
            {{ line.label }}｜{{ marker.stat_date }}｜掌握度
            {{ (marker.accuracy * 100).toFixed(2) }}% · 样本 {{ marker.sample }} 题
          </title>
        </circle>
      </g>

      <g class="axis">
        <text
          v-for="tick in xTicks"
          :key="tick.label + tick.x"
          :x="tick.x"
          :y="HEIGHT - 12"
          class="axis-text"
          text-anchor="middle"
        >
          {{ tick.label }}
        </text>
      </g>
    </svg>

    <ul class="chart__legend">
      <li v-for="line in lines" :key="`legend-${line.chapter_id}`" class="chart__legend-item">
        <span class="chart__swatch" :style="{ background: line.color }" aria-hidden="true"></span>
        {{ line.label }}
      </li>
    </ul>

    <p class="chart__hint">圆点大小表示样本量；没有做题的日期不会被补成 0%，也不会被连线。</p>
  </div>
</template>

<style scoped>
.chart {
  width: 100%;
}

svg {
  width: 100%;
  height: auto;
  display: block;
}

.grid {
  stroke: var(--border);
  stroke-width: 1;
}

.axis-text {
  font-size: 10px;
  fill: var(--text-faint);
}

.line {
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.dot {
  fill-opacity: 0.9;
  stroke: var(--surface);
  stroke-width: 1.5;
}

.threshold {
  stroke: #f59e0b;
  stroke-width: 1;
  stroke-dasharray: 4 4;
}

.threshold-label {
  fill: #f59e0b;
  font-size: 10px;
}

.chart__legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2) var(--sp-3);
  margin: var(--sp-2) 0 0;
  padding: 0;
  list-style: none;
}

.chart__legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--text-muted);
}

.chart__swatch {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  display: inline-block;
}

.chart__hint {
  margin-top: var(--sp-1);
  font-size: 11px;
  color: var(--text-faint);
}
</style>
