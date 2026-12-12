<script setup>
import { computed } from 'vue'

/**
 * 掌握度趋势图（纯 SVG，无图表库）。
 *
 * 需求 §2.2 的两条硬规则都体现在这里：
 * 1. 用 time 轴（按真实日期比例定 x），**缺失日期不补点、不连线段**；
 * 2. `sample` 决定点的半径——做 1 题和做 20 题看起来不该一样可信。
 *
 * accuracy 是 0~1 小数，纵轴按 0/50/100% 标注。
 */
const props = defineProps({
  points: { type: Array, default: () => [] },
})

const WIDTH = 680
const HEIGHT = 220
const PAD = { top: 16, right: 16, bottom: 28, left: 40 }

const DAY_MS = 24 * 60 * 60 * 1000

const validPoints = computed(() =>
  props.points
    .filter((point) => point.stat_date && point.accuracy !== null)
    .map((point) => ({ ...point, time: Date.parse(`${point.stat_date}T00:00:00Z`) }))
    .filter((point) => Number.isFinite(point.time))
    .sort((left, right) => left.time - right.time),
)

const domain = computed(() => {
  const list = validPoints.value
  if (!list.length) return { min: 0, max: 1 }
  const min = list[0].time
  const max = list[list.length - 1].time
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
  return Math.min(7, 3 + Math.sqrt(count) * 0.9)
}

/** 连续点之间按日期断线：隔了一天以上就重新起一段，不画跨空档的直线。 */
const segments = computed(() => {
  const result = []
  let current = []
  validPoints.value.forEach((point) => {
    const previous = current.at(-1)
    if (previous) {
      const gapDays = Math.round((point.time - previous.time) / DAY_MS)
      if (gapDays > 1) {
        result.push(current)
        current = []
      }
    }
    current.push(point)
  })
  if (current.length) result.push(current)
  return result
})

const polylines = computed(() =>
  segments.value
    .filter((segment) => segment.length > 1)
    .map((segment) =>
      segment.map((point) => `${xOf(point.time).toFixed(1)},${yOf(point.accuracy).toFixed(1)}`).join(' '),
    ),
)

const markers = computed(() =>
  validPoints.value.map((point) => ({
    ...point,
    x: xOf(point.time),
    y: yOf(point.accuracy),
    r: radiusOf(point.sample),
  })),
)

const yTicks = [0, 0.5, 1].map((value) => ({
  value,
  y: yOf(value),
  label: `${Math.round(value * 100)}%`,
}))

/** x 轴只标首、中、尾，避免密集日期互相压字。 */
const xTicks = computed(() => {
  const list = validPoints.value
  if (!list.length) return []
  const indexes = [...new Set([0, Math.floor((list.length - 1) / 2), list.length - 1])]
  return indexes.map((index) => ({
    x: xOf(list[index].time),
    label: list[index].stat_date.slice(5),
  }))
})
</script>

<template>
  <div class="chart">
    <svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" role="img" aria-label="掌握度趋势图">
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
        <text v-for="tick in yTicks" :key="`label-${tick.value}`" :x="PAD.left - 8" :y="tick.y + 4" class="axis-text" text-anchor="end">
          {{ tick.label }}
        </text>
      </g>

      <!-- 断开的折线：缺失日期不连线 -->
      <polyline
        v-for="(line, index) in polylines"
        :key="index"
        :points="line"
        class="line"
        fill="none"
      />

      <!-- 单点段（前后都断档）也要有可见标记 -->
      <circle
        v-for="marker in markers"
        :key="`${marker.chapter_id}-${marker.stat_date}`"
        :cx="marker.x"
        :cy="marker.y"
        :r="marker.r"
        class="dot"
      >
        <title>
          掌握度 {{ Math.round(marker.accuracy * 100) }}% · 样本 {{ marker.sample }} 题
        </title>
      </circle>

      <g class="axis">
        <text v-for="tick in xTicks" :key="tick.label + tick.x" :x="tick.x" :y="HEIGHT - 8" class="axis-text" text-anchor="middle">
          {{ tick.label }}
        </text>
      </g>
    </svg>

    <p class="chart__legend">圆点大小表示样本量；没有做题的日期不会被补成 0%。</p>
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
  stroke: var(--brand-600);
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.dot {
  fill: var(--brand-600);
  fill-opacity: 0.85;
  stroke: var(--surface);
  stroke-width: 1.5;
}

.chart__legend {
  margin-top: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}
</style>
