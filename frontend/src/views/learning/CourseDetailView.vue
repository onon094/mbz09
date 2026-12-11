<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { learningApi } from '@/api'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { formatDuration, formatDurationCn, formatRelativeDay } from '@/utils/datetime'
import { buildCoverUrl } from '@/utils/cover'

const route = useRoute()

const course = ref(null)
const loading = ref(false)
const error = ref(null)
const openChapters = ref([])
const coverFailed = ref(false)
let seq = 0

const courseId = computed(() => route.params.courseId)

/**
 * Hero 封面地址：平台封面在防盗链 OSS 上，必须走同源代理（见 utils/cover.js）。
 * 详情页取 1440 宽，作为背景大图够用且不至于太糊。
 */
const heroCoverSrc = computed(() => {
  if (!course.value || coverFailed.value) return ''
  return buildCoverUrl(course.value.cover, { width: 1440 })
})

const isNotFound = computed(() => error.value?.code === 'NOT_FOUND')

/** 老师平台课程接口不返回章节与进度，两个能力都要按实际数据判断，不能假定存在。 */
const hasChapters = computed(() => Boolean(course.value?.chapters?.length))
const hasProgress = computed(
  () => typeof course.value?.progressPercent === 'number' && course.value?.hasProgress !== false,
)

/** 继续学习优先回到上次讲次；没有记录则从第一章第一讲开始。 */
const continueTarget = computed(() => {
  if (!course.value || !hasChapters.value) return null
  const allVideos = course.value.chapters.flatMap((chapter) => chapter.videos)
  const last = allVideos.find((video) => video.id === course.value.lastVideoId)
  const first = allVideos[0]
  const target = last || first
  return target ? `/learning/${course.value.id}/${target.id}` : null
})

const continueLabel = computed(() => {
  if (!course.value) return '开始学习'
  if (!course.value.lastVideoId) return '开始学习'
  return course.value.status === 'completed' ? '回顾课程' : '继续学习'
})

const totalVideos = computed(() => {
  if (!course.value) return 0
  return course.value.chapters.reduce((sum, chapter) => sum + chapter.videos.length, 0)
})

/** Hero 信息行：只展示真实存在的字段，避免出现「0 章 0 讲」。 */
const metaItems = computed(() => {
  if (!course.value) return []
  const items = []
  const lessons = course.value.lessonCount || totalVideos.value
  if (lessons) items.push(`${lessons} 讲`)
  const duration = formatDurationCn(course.value.durationSeconds)
  if (duration) items.push(duration)
  if (hasChapters.value) items.push(`${course.value.chapters.length} 章`)
  if (course.value.lastStudiedAt) {
    items.push(`上次学习 ${formatRelativeDay(course.value.lastStudiedAt)}`)
  }
  return items
})

async function load() {
  const id = courseId.value
  if (!id) return

  const current = ++seq
  loading.value = true
  error.value = null
  coverFailed.value = false

  try {
    const data = await learningApi.getCourse(id)
    if (current !== seq) return
    if (!data) {
      const failure = new Error('课程数据为空')
      failure.code = 'NOT_FOUND'
      failure.status = 404
      throw failure
    }
    course.value = data
    // 默认展开上次学习所在章节，没有记录则展开第一章。
    const activeChapter = data.chapters.find((chapter) =>
      chapter.videos.some((video) => video.id === data.lastVideoId),
    )
    openChapters.value = [activeChapter?.id || data.chapters[0]?.id].filter(Boolean)
  } catch (failure) {
    if (current !== seq) return
    course.value = null
    error.value = failure
  } finally {
    if (current === seq) loading.value = false
  }
}

function toggleChapter(chapterId) {
  const index = openChapters.value.indexOf(chapterId)
  if (index >= 0) openChapters.value.splice(index, 1)
  else openChapters.value.push(chapterId)
}

function isOpen(chapterId) {
  return openChapters.value.includes(chapterId)
}

function chapterCompletedCount(chapter) {
  return chapter.videos.filter((video) => video.completed).length
}

watch(courseId, load, { immediate: true })
</script>

<template>
  <div class="detail page">
    <nav class="crumb" aria-label="面包屑">
      <RouterLink to="/learning" class="crumb__link">我的课程</RouterLink>
      <span class="crumb__sep" aria-hidden="true">/</span>
      <span class="crumb__current">{{ course?.title || '课程详情' }}</span>
    </nav>

    <LoadingState v-if="loading" text="正在加载课程详情…" :rows="4" />

    <EmptyState
      v-else-if="isNotFound"
      title="课程不存在或未授权"
      description="该课程可能已下架，或当前账号在老师平台没有对应的学习授权。授权变更后请刷新页面。"
    >
      <RouterLink to="/learning" class="btn btn--primary">返回我的课程</RouterLink>
    </EmptyState>

    <ErrorState
      v-else-if="error"
      :error="error"
      title="课程详情加载失败"
      description="课程详情由老师平台提供，可能暂时不可达。"
      @retry="load"
    />

    <template v-else-if="course">
      <section class="hero" :data-theme="course.theme" :data-has-cover="heroCoverSrc ? 'true' : 'false'">
        <img
          v-if="heroCoverSrc"
          class="hero__cover"
          :src="heroCoverSrc"
          alt=""
          aria-hidden="true"
          referrerpolicy="no-referrer"
          @error="coverFailed = true"
        />
        <div class="hero__main">
          <p class="hero__eyebrow">老师平台课程</p>
          <h1 class="hero__title">{{ course.title }}</h1>
          <p v-if="course.intro" class="hero__intro">{{ course.intro }}</p>
          <ul class="hero__meta">
            <li v-if="course.teacher">{{ course.teacher }}</li>
            <li v-for="item in metaItems" :key="item">{{ item }}</li>
          </ul>
        </div>

        <div class="hero__side">
          <div
            v-if="hasProgress"
            class="progress-ring"
            :style="{ '--pct': `${course.progressPercent}%` }"
          >
            <span class="progress-ring__value">{{ course.progressPercent }}%</span>
            <span class="progress-ring__label">学习进度</span>
          </div>
          <RouterLink v-if="continueTarget" :to="continueTarget" class="btn btn--primary hero__cta">
            {{ continueLabel }}
          </RouterLink>
          <p v-else class="hero__hint">
            {{ hasChapters ? '该课程暂无可播放的讲次' : '章节与播放能力待平台接口接入' }}
          </p>
        </div>
      </section>

      <section class="chapters">
        <header class="chapters__head">
          <h2>课程目录</h2>
          <p class="chapters__hint">
            {{
              hasChapters
                ? '章节与视频来自老师平台；播放与进度功能在后续阶段接入，当前仅展示结构。'
                : '老师平台的课程列表接口不返回章节与视频明细，接入章节接口后此处会自动出现目录。'
            }}
          </p>
        </header>

        <div v-if="!hasChapters" class="pending">
          <p class="pending__title">目录数据待接入</p>
          <p class="pending__desc">
            当前只从平台拿到课程的名称、封面、简介、讲次数与总时长。
            章节、视频地址与播放进度需要平台额外提供接口，本页不会用占位数据填充目录。
          </p>
        </div>

        <ul v-else class="chapter-list">
          <li v-for="(chapter, index) in course.chapters" :key="chapter.id" class="chapter">
            <button
              type="button"
              class="chapter__head"
              :aria-expanded="isOpen(chapter.id)"
              :aria-controls="`chapter-${chapter.id}`"
              @click="toggleChapter(chapter.id)"
            >
              <span class="chapter__index" aria-hidden="true">{{ index + 1 }}</span>
              <span class="chapter__title">{{ chapter.title }}</span>
              <span class="chapter__count">
                {{ chapterCompletedCount(chapter) }} / {{ chapter.videos.length }} 讲
              </span>
              <span class="chapter__caret" :class="{ 'is-open': isOpen(chapter.id) }" aria-hidden="true">
                ▾
              </span>
            </button>

            <ul v-show="isOpen(chapter.id)" :id="`chapter-${chapter.id}`" class="video-list">
              <li v-for="video in chapter.videos" :key="video.id">
                <RouterLink
                  :to="`/learning/${course.id}/${video.id}`"
                  class="video"
                  :class="{
                    'is-done': video.completed,
                    'is-current': video.id === course.lastVideoId,
                  }"
                >
                  <span class="video__state" aria-hidden="true">
                    <template v-if="video.completed">✓</template>
                    <template v-else>▷</template>
                  </span>
                  <span class="video__title">{{ video.title }}</span>
                  <span v-if="video.id === course.lastVideoId" class="badge badge--brand">上次学到</span>
                  <span class="video__duration">{{ formatDuration(video.durationSeconds) }}</span>
                  <span class="visually-hidden">{{ video.completed ? '已完成' : '未完成' }}</span>
                </RouterLink>
              </li>
            </ul>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.detail {
  padding-top: var(--sp-4);
  padding-bottom: var(--sp-7);
}

.crumb {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 12px;
  color: var(--text-faint);
  margin-bottom: var(--sp-3);
}

.crumb__link:hover {
  color: var(--brand-600);
}

.crumb__sep {
  color: var(--border-strong);
}

.crumb__current {
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hero {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-6);
  padding: var(--sp-6);
  border-radius: var(--radius-lg);
  background: linear-gradient(135deg, var(--hero-from), var(--hero-to));
  color: #fff;
  flex-wrap: wrap;
}

/* 有封面时铺满整个 Hero，并用深色遮罩保证文字对比度 */
.hero__cover {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.hero[data-has-cover='true']::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    100deg,
    rgba(12, 18, 32, 0.9) 0%,
    rgba(12, 18, 32, 0.74) 52%,
    rgba(12, 18, 32, 0.42) 100%
  );
}

.hero__main,
.hero__side {
  position: relative;
  z-index: 1;
}

.hero[data-theme='indigo'] {
  --hero-from: #4338ca;
  --hero-to: #6366f1;
}

.hero[data-theme='sky'] {
  --hero-from: #0369a1;
  --hero-to: #0ea5e9;
}

.hero[data-theme='teal'] {
  --hero-from: #0f766e;
  --hero-to: #14b8a6;
}

.hero[data-theme='amber'] {
  --hero-from: #92400e;
  --hero-to: #d97706;
}

.hero[data-theme='rose'] {
  --hero-from: #9d174d;
  --hero-to: #db2777;
}

.hero__main {
  flex: 1;
  min-width: 260px;
}

.hero__eyebrow {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.72);
}

.hero__title {
  margin-top: var(--sp-2);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.01em;
  line-height: 1.35;
}

.hero__intro {
  margin-top: var(--sp-2);
  font-size: 13px;
  line-height: 1.75;
  color: rgba(255, 255, 255, 0.86);
  max-width: 62ch;
}

.hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-3);
  margin: var(--sp-3) 0 0;
  padding: 0;
  list-style: none;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.78);
}

.hero__meta li {
  position: relative;
}

.hero__meta li + li::before {
  content: '·';
  margin-right: var(--sp-3);
  color: rgba(255, 255, 255, 0.45);
}

.hero__side {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--sp-3);
  flex: 0 0 auto;
}

.progress-ring {
  --pct: 0%;
  position: relative;
  width: 96px;
  height: 96px;
  border-radius: 50%;
  background: conic-gradient(#fff var(--pct), rgba(255, 255, 255, 0.24) var(--pct));
  display: grid;
  place-items: center;
}

.progress-ring::after {
  content: '';
  position: absolute;
  inset: 8px;
  border-radius: 50%;
  background: rgba(17, 24, 39, 0.18);
  backdrop-filter: blur(2px);
}

.progress-ring__value {
  position: relative;
  z-index: 1;
  font-size: 20px;
  font-weight: 700;
}

.progress-ring__label {
  position: absolute;
  bottom: 24px;
  z-index: 1;
  font-size: 10px;
  color: rgba(255, 255, 255, 0.8);
}

.hero__cta {
  background: #fff;
  border-color: #fff;
  color: var(--brand-700);
  font-weight: 550;
}

.hero__cta:hover {
  background: rgba(255, 255, 255, 0.9);
  color: var(--brand-700);
}

.hero__hint {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.75);
}

.chapters {
  margin-top: var(--sp-6);
}

.chapters__head {
  margin-bottom: var(--sp-3);
}

.chapters__head h2 {
  font-size: 18px;
  font-weight: 650;
}

.chapters__hint {
  margin-top: var(--sp-1);
  font-size: 12px;
  color: var(--text-faint);
  line-height: 1.7;
}

.pending {
  padding: var(--sp-5);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.pending__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
}

.pending__desc {
  margin-top: var(--sp-2);
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-muted);
  max-width: 70ch;
}

.chapter-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.chapter {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}

.chapter__head {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  width: 100%;
  padding: var(--sp-3) var(--sp-4);
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.chapter__head:hover {
  background: var(--surface-2);
}

.chapter__index {
  flex: 0 0 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--brand-100);
  color: var(--brand-700);
  font-size: 11px;
  font-weight: 600;
  display: grid;
  place-items: center;
}

.chapter__title {
  flex: 1;
  font-size: 14px;
  font-weight: 550;
}

.chapter__count {
  font-size: 12px;
  color: var(--text-faint);
}

.chapter__caret {
  color: var(--text-faint);
  font-size: 12px;
  transition: transform 0.18s ease;
}

.chapter__caret.is-open {
  transform: rotate(180deg);
}

.video-list {
  margin: 0;
  padding: 0 0 var(--sp-2);
  list-style: none;
  border-top: 1px solid var(--border);
}

.video {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  padding: 10px var(--sp-4);
  font-size: 13px;
  color: var(--text-muted);
  transition: background 0.15s ease;
}

.video:hover {
  background: var(--brand-50);
  color: var(--text);
}

.video__state {
  flex: 0 0 18px;
  text-align: center;
  color: var(--text-faint);
  font-size: 12px;
}

.video.is-done .video__state {
  color: var(--success-600);
}

.video.is-current {
  background: var(--brand-50);
}

.video.is-current .video__title {
  color: var(--brand-700);
  font-weight: 550;
}

.video__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.video__duration {
  font-size: 11px;
  color: var(--text-faint);
  font-variant-numeric: tabular-nums;
}

@media (max-width: 768px) {
  .hero {
    padding: var(--sp-5);
    gap: var(--sp-5);
  }

  .hero__title {
    font-size: 20px;
  }

  .hero__side {
    flex-direction: row;
    align-items: center;
    gap: var(--sp-4);
    width: 100%;
  }

  .progress-ring {
    width: 76px;
    height: 76px;
  }

  .progress-ring__value {
    font-size: 16px;
  }

  .progress-ring__label {
    bottom: 18px;
  }

  .chapter__count {
    display: none;
  }
}
</style>
