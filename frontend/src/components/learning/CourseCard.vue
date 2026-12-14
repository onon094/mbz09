<script setup>
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { formatDurationCn, formatRelativeDay } from '@/utils/datetime'
import { buildCoverUrl } from '@/utils/cover'

/**
 * 课程卡片。
 *
 * 数据有两种来源，必须都能正确渲染：
 * 1. 老师平台真实数据：有 cover 封面图、lessonCount 讲次、durationSeconds 时长，
 *    但**没有学习进度**（平台课程接口不返回进度），此时不显示进度条与状态徽标；
 * 2. Mock/后端数据：有进度与状态，按原样展示。
 *
 * 整卡是一个链接，内部不放按钮，避免嵌套交互元素。
 */
const props = defineProps({
  course: { type: Object, required: true },
})

const STATUS_META = {
  learning: { label: '学习中', variant: 'badge--brand' },
  completed: { label: '已完成', variant: 'badge--success' },
  not_started: { label: '未开始', variant: '' },
}

const CTA_LABEL = {
  learning: '继续学习',
  completed: '回顾课程',
  not_started: '查看课程',
}

/** 封面图加载失败时回退到渐变 + 首字，避免出现破图。 */
const coverFailed = ref(false)
const coverLoaded = ref(false)

/**
 * 封面地址。
 *
 * 平台封面存放在开了 Referer 防盗链的 OSS 上，浏览器直连必定 403，
 * 必须换成同源代理地址（见 utils/cover.js 与 vite.config.js 的 /cover-proxy）。
 * 卡片按 2 倍屏取 640 宽，单图约 40KB。
 */
const coverSrc = computed(() => buildCoverUrl(props.course.cover, { width: 640 }))

const hasCover = computed(() => Boolean(coverSrc.value) && !coverFailed.value)

const hasProgress = computed(
  () => props.course.hasProgress !== false && typeof props.course.progressPercent === 'number',
)

const statusMeta = computed(() => STATUS_META[props.course.status] || STATUS_META.not_started)

const ctaLabel = computed(() => CTA_LABEL[props.course.status] || CTA_LABEL.not_started)

const lessonText = computed(() => {
  const lessons = props.course.lessonCount || props.course.videoCount || 0
  return lessons ? `${lessons} 讲` : ''
})

const durationText = computed(() => formatDurationCn(props.course.durationSeconds))

const metaText = computed(() => {
  const parts = [lessonText.value, durationText.value].filter(Boolean)
  return parts.join(' · ')
})

const progressText = computed(() => {
  if (!hasProgress.value) return ''
  const total = props.course.videoCount || 0
  if (!total) return `${props.course.progressPercent}%`
  return `${props.course.progressPercent}%`
})

const lastStudiedText = computed(() => {
  if (!props.course.lastStudiedAt) return ''
  return `上次学习 ${formatRelativeDay(props.course.lastStudiedAt)}`
})

const coverMark = computed(() =>
  (props.course.title || '课').replace(/^演示|（演示课程）$/g, '').slice(0, 1),
)

const ariaLabel = computed(() => {
  const parts = [props.course.title]
  if (props.course.teacher) parts.push(props.course.teacher)
  parts.push(metaText.value || '课程详情')
  return parts.join('，')
})
</script>

<template>
  <RouterLink
    :to="`/learning/${course.id}`"
    class="card"
    :data-theme="course.theme || 'indigo'"
    :data-has-cover="hasCover ? 'true' : 'false'"
    :aria-label="ariaLabel"
  >
    <div class="card__cover">
      <img
        v-if="hasCover"
        class="card__cover-img"
        :class="{ 'is-loaded': coverLoaded }"
        :src="coverSrc"
        :alt="`${course.title} 封面`"
        loading="lazy"
        decoding="async"
        referrerpolicy="no-referrer"
        @load="coverLoaded = true"
        @error="coverFailed = true"
      />
      <span v-if="hasCover && !coverLoaded" class="card__skeleton" aria-hidden="true" />
      <span v-else-if="!hasCover" class="card__placeholder" aria-hidden="true">
        <span class="card__monogram">{{ coverMark }}</span>
        <span class="card__placeholder-text">码帮智 · 智能课程</span>
      </span>

      <span v-if="hasProgress" class="card__status badge" :class="statusMeta.variant">
        {{ statusMeta.label }}
      </span>
      <span v-if="hasProgress" class="card__percent">{{ course.progressPercent }}%</span>
    </div>

    <div class="card__body">
      <h3 class="card__title">{{ course.title }}</h3>

      <p class="card__meta">
        <span v-if="course.teacher">{{ course.teacher }}</span>
        <span v-if="course.teacher && metaText" class="card__dot" aria-hidden="true">·</span>
        <span v-if="metaText">{{ metaText }}</span>
      </p>

      <p v-if="course.intro" class="card__intro">{{ course.intro }}</p>

      <div v-if="hasProgress" class="card__progress">
        <div
          class="bar"
          role="progressbar"
          :aria-valuenow="course.progressPercent"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-label="`${course.title} 学习进度`"
        >
          <span class="bar__fill" :style="{ width: `${course.progressPercent}%` }" />
        </div>
        <span class="card__progress-text">{{ progressText }}</span>
      </div>

      <p v-if="lastStudiedText" class="card__last">{{ lastStudiedText }}</p>

      <span class="card__cta">
        {{ ctaLabel }}
        <span class="card__arrow" aria-hidden="true">→</span>
      </span>
    </div>
  </RouterLink>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  overflow: hidden;
  transition:
    border-color 0.18s ease,
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.card:hover {
  border-color: var(--brand-500);
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.card__cover {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  /* 16:9 与平台封面比例一致，图片铺满不留白；比固定 132px 更有版式感。 */
  aspect-ratio: 16 / 9;
  background: linear-gradient(135deg, var(--cover-from), var(--cover-to));
  overflow: hidden;
}

.card__cover-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  opacity: 0;
  transition:
    opacity 0.28s ease,
    transform 0.35s ease;
}

.card__cover-img.is-loaded {
  opacity: 1;
}

.card:hover .card__cover-img {
  transform: scale(1.04);
}

/* 图片下载中的占位微光，避免卡片先是一片空白再突然跳图 */
.card__skeleton {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    100deg,
    rgba(255, 255, 255, 0.05) 32%,
    rgba(255, 255, 255, 0.22) 50%,
    rgba(255, 255, 255, 0.05) 68%
  );
  background-size: 220% 100%;
  animation: card-shimmer 1.2s ease-in-out infinite;
}

@keyframes card-shimmer {
  from {
    background-position: 150% 0;
  }
  to {
    background-position: -50% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .card__skeleton {
    animation: none;
  }

  .card__cover-img,
  .card:hover .card__cover-img {
    transition: none;
    transform: none;
  }
}

/* 有封面时加一层底部渐变，保证状态徽标与百分比在各种图上都清晰 */
.card[data-has-cover='true'] .card__cover::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.22) 0%, transparent 42%, rgba(15, 23, 42, 0.34) 100%);
  pointer-events: none;
}

.card[data-has-cover='true'] .card__status,
.card[data-has-cover='true'] .card__percent {
  z-index: 1;
}

.card[data-theme='indigo'] {
  --cover-from: #4f46e5;
  --cover-to: #7c7bf5;
}

.card[data-theme='sky'] {
  --cover-from: #0ea5e9;
  --cover-to: #67c8f5;
}

.card[data-theme='teal'] {
  --cover-from: #0f9f7a;
  --cover-to: #4dc9ac;
}

.card[data-theme='amber'] {
  --cover-from: #b45309;
  --cover-to: #e0a04a;
}

.card[data-theme='rose'] {
  --cover-from: #be185d;
  --cover-to: #ee7fa8;
}

/* 无封面时的占位：渐变底 + 柔光 + 单字徽记，避免整片纯色块 */
.card__placeholder {
  position: relative;
  z-index: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.card__placeholder::before {
  content: '';
  position: absolute;
  z-index: -1;
  width: 148px;
  height: 148px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 255, 255, 0.32), rgba(255, 255, 255, 0) 70%);
}

.card__placeholder::after {
  content: '';
  position: absolute;
  z-index: -1;
  inset: -14px -26px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.18);
  transform: rotate(-12deg);
}

.card__monogram {
  font-size: 38px;
  font-weight: 700;
  line-height: 1;
  color: rgba(255, 255, 255, 0.94);
  letter-spacing: -0.02em;
  text-shadow: 0 2px 10px rgba(15, 23, 42, 0.18);
}

.card__placeholder-text {
  font-size: 11px;
  letter-spacing: 0.14em;
  color: rgba(255, 255, 255, 0.72);
}

.card__status {
  position: absolute;
  top: var(--sp-2);
  left: var(--sp-2);
  background: rgba(255, 255, 255, 0.92);
}

.card__status.badge--brand {
  background: var(--brand-100);
}

.card__status.badge--success {
  background: var(--success-100);
}

.card__percent {
  position: absolute;
  right: var(--sp-3);
  bottom: var(--sp-2);
  font-size: 12px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.9);
}

.card__body {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  padding: var(--sp-4);
  flex: 1;
}

.card__title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 42px;
}

.card__meta {
  display: flex;
  align-items: center;
  gap: var(--sp-1);
  font-size: 12px;
  color: var(--text-faint);
}

.card__intro {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card__dot {
  color: var(--border-strong);
}

.card__progress {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  margin-top: var(--sp-1);
}

.bar {
  flex: 1;
  height: 6px;
  border-radius: var(--radius-pill);
  background: var(--surface-3);
  overflow: hidden;
}

.bar__fill {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--brand-500), var(--teal-500));
  transition: width 0.3s ease;
}

.card__progress-text {
  font-size: 11px;
  color: var(--text-faint);
  white-space: nowrap;
}

.card__last {
  font-size: 11px;
  color: var(--text-faint);
}

.card__cta {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  margin-top: auto;
  padding-top: var(--sp-2);
  font-size: 13px;
  font-weight: 500;
  color: var(--brand-600);
}

.card__arrow {
  transition: transform 0.18s ease;
}

.card:hover .card__arrow {
  transform: translateX(3px);
}
</style>
