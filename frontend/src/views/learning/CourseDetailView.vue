<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { learningApi } from '@/api'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { buildCoverUrl } from '@/utils/cover'
import { formatDurationCn } from '@/utils/datetime'

/**
 * 课程详情（只读）。
 *
 * 2026-12-12 组长裁决后收缩：
 * - 不做课程管理、不做课程视频：章节、讲次、播放地址、学习进度全部不展示，
 *   原来「目录数据待接入」的占位块与「继续学习」CTA 一并移除，避免页面上挂着一堆待接入提示；
 * - 只展示平台真实给了的课程级信息：封面、标题、简介、讲次数、总时长、科目；
 * - 新增「课程资料」区块：平台若返回 materials 就列出，没有就如实说没有，不放假文件。
 *
 * 封面走同源代理，原因见 utils/cover.js（平台 OSS 开了 Referer 防盗链）。
 */
const route = useRoute()
const auth = useAuthStore()

const course = ref(null)
const loading = ref(false)
const error = ref(null)
const coverFailed = ref(false)
let seq = 0

const courseId = computed(() => route.params.courseId)

const isNotFound = computed(() => error.value?.code === 'NOT_FOUND')

/** Hero 封面取 1440 宽，作为背景大图够用且不至于太糊。 */
const heroCoverSrc = computed(() => {
  if (!course.value || coverFailed.value) return ''
  return buildCoverUrl(course.value.cover, { width: 1440 })
})

/** 信息行只展示真实存在的字段，避免出现「0 讲」。教师姓名平台不返回时自动略过。 */
const metaItems = computed(() => {
  if (!course.value) return []
  const items = []
  if (course.value.teacher) items.push(course.value.teacher)
  // 平台字段是 lessonNum；后端/Mock 可能只给 video_count，两个都认。
  const lessons = course.value.lessonCount || course.value.videoCount
  if (lessons) items.push(`${lessons} 讲`)
  const duration = formatDurationCn(course.value.durationSeconds)
  if (duration) items.push(duration)
  if (course.value.subjectName) items.push(course.value.subjectName)
  return items
})

/** 课程资料：平台未提供时为 null，界面显示空态而不是假列表。 */
const materials = computed(() => {
  const list = course.value?.materials
  return Array.isArray(list) ? list.filter(Boolean) : null
})

async function load() {
  const id = courseId.value
  if (!id) return

  const current = ++seq
  loading.value = true
  error.value = null
  coverFailed.value = false

  try {
    const data = await learningApi.getCourse(id, { authorized: auth.isAuthenticated })
    if (current !== seq) return
    if (!data) {
      const failure = new Error('课程数据为空')
      failure.code = 'NOT_FOUND'
      failure.status = 404
      throw failure
    }
    course.value = data
  } catch (failure) {
    if (current !== seq) return
    course.value = null
    error.value = failure
  } finally {
    if (current === seq) loading.value = false
  }
}

watch([courseId, () => auth.token], load, { immediate: true })
</script>

<template>
  <div class="detail page">
    <nav class="crumb" aria-label="面包屑">
      <RouterLink to="/learning" class="crumb__link">课程</RouterLink>
      <span class="crumb__sep" aria-hidden="true">/</span>
      <span class="crumb__current">{{ course?.title || '课程详情' }}</span>
    </nav>

    <LoadingState v-if="loading" text="正在加载课程详情…" :rows="4" />

    <EmptyState
      v-else-if="isNotFound"
      title="课程不存在或未授权"
      description="该课程可能已下架，或当前账号在老师平台没有对应的访问授权。授权变更后请刷新页面。"
    >
      <RouterLink to="/learning" class="btn btn--primary">返回课程列表</RouterLink>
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
            <li v-for="item in metaItems" :key="item">{{ item }}</li>
          </ul>
        </div>

        <div class="hero__side">
          <p class="hero__note">课程学习在老师平台进行，这里只提供课程信息与资料。</p>
          <RouterLink to="/learning" class="btn hero__back">返回课程列表</RouterLink>
        </div>
      </section>

      <section class="block">
        <header class="block__head">
          <h2>课程简介</h2>
        </header>
        <p v-if="course.intro" class="block__text">{{ course.intro }}</p>
        <p v-else class="block__text block__text--muted">平台未提供课程简介。</p>
      </section>

      <section class="block">
        <header class="block__head">
          <h2>课程资料</h2>
          <p class="block__hint">资料随课程由老师平台维护。</p>
        </header>

        <ul v-if="materials && materials.length" class="materials">
          <li v-for="(item, index) in materials" :key="item.id || index" class="material">
            <span class="material__icon" aria-hidden="true">▤</span>
            <span class="material__name">{{ item.title || item.name || '课程资料' }}</span>
            <span v-if="item.type" class="material__type">{{ item.type }}</span>
            <a
              v-if="item.url"
              class="material__link"
              :href="item.url"
              target="_blank"
              rel="noopener noreferrer"
            >
              下载
            </a>
            <span v-else class="material__pending">暂不可下载</span>
          </li>
        </ul>

        <div v-else class="empty-note">
          <p class="empty-note__title">该课程暂未提供配套资料</p>
          <p class="empty-note__desc">
            平台当前的课程接口只返回课程级信息（标题、封面、简介、讲次数、时长），
            没有课件与附件。等平台开放资料接口后，这里会直接列出可下载文件；
            本页不会用假文件占位。需要资料时可以先问右下角的智能客服。
          </p>
        </div>
      </section>

      <section class="block">
        <header class="block__head">
          <h2>学习说明</h2>
        </header>
        <ul class="notes">
          <li>章节、视频与学习进度由老师平台提供，本平台不做课程管理，也不重复维护这些数据。</li>
          <li>课程访问权限以老师平台授权为准；本平台看不到某门课，说明平台侧没有该授权。</li>
          <li>课程内容、报名与权益相关问题，可以直接问右下角的智能客服。</li>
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
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-6);
  padding: var(--sp-6);
  min-height: 220px;
  border-radius: var(--radius-lg);
  background: linear-gradient(135deg, var(--hero-from), var(--hero-to));
  color: #fff;
  flex-wrap: wrap;
}

.hero__cover {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

/* 有封面时压一层深色遮罩，保证标题与元信息可读 */
.hero[data-has-cover='true']::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    100deg,
    rgba(12, 18, 32, 0.92) 0%,
    rgba(12, 18, 32, 0.76) 52%,
    rgba(12, 18, 32, 0.46) 100%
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
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  max-width: 62ch;
}

.hero__eyebrow {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.72);
  font-weight: 600;
}

.hero__title {
  font-size: 27px;
  line-height: 1.3;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.hero__intro {
  font-size: 13.5px;
  line-height: 1.75;
  color: rgba(255, 255, 255, 0.84);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.hero__meta {
  display: flex;
  gap: var(--sp-4);
  margin: var(--sp-2) 0 0;
  padding: 0;
  list-style: none;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.82);
  flex-wrap: wrap;
}

.hero__side {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sp-2);
  max-width: 30ch;
}

.hero__note {
  font-size: 12px;
  line-height: 1.7;
  color: rgba(255, 255, 255, 0.78);
}

.hero__back {
  height: 36px;
  padding: 0 var(--sp-4);
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.24);
}

.hero__back:hover {
  background: rgba(255, 255, 255, 0.22);
}

/* ---------- 区块 ---------- */
.block {
  margin-top: var(--sp-5);
  padding: var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
}

.block__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--sp-3);
  margin-bottom: var(--sp-3);
  flex-wrap: wrap;
}

.block__head h2 {
  font-size: 16px;
  font-weight: 640;
}

.block__hint {
  font-size: 12px;
  color: var(--text-faint);
}

.block__text {
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--text-muted);
}

.block__text--muted {
  color: var(--text-faint);
}

/* ---------- 资料 ---------- */
.materials {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.material {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: var(--sp-3);
  background: var(--surface-2);
  border-radius: var(--radius);
  font-size: 13px;
}

.material__icon {
  color: var(--brand-600);
}

.material__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.material__type {
  font-size: 11px;
  color: var(--text-faint);
  background: var(--surface-3);
  border-radius: var(--radius-pill);
  padding: 2px 8px;
}

.material__link {
  font-size: 12px;
  color: var(--brand-600);
}

.material__pending {
  font-size: 12px;
  color: var(--text-faint);
}

.empty-note {
  padding: var(--sp-4);
  border: 1px dashed var(--border);
  border-radius: var(--radius);
}

.empty-note__title {
  font-size: 13px;
  font-weight: 600;
}

.empty-note__desc {
  margin-top: var(--sp-2);
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--text-muted);
}

/* ---------- 说明 ---------- */
.notes {
  margin: 0;
  padding-left: var(--sp-4);
  font-size: 13px;
  line-height: 1.95;
  color: var(--text-muted);
}

@media (max-width: 768px) {
  .hero {
    padding: var(--sp-5);
    min-height: 180px;
  }

  .hero__title {
    font-size: 21px;
  }

  .block {
    padding: var(--sp-4);
  }
}
</style>
