<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  courseSource,
  ensurePracticeToken,
  practiceApi,
  setPracticeIdentity,
} from '@/api'
import { isPlatformSessionExpired } from '@/api/error'
import CoursePicker from '@/components/practice/CoursePicker.vue'
import ExistingSessionDialog from '@/components/practice/ExistingSessionDialog.vue'
import KnowledgePointPicker from '@/components/practice/KnowledgePointPicker.vue'
import PracticeTabs from '@/components/practice/PracticeTabs.vue'
import { useAuthStore } from '@/stores'
import { clearDraft } from '@/utils/practiceDraft'
import {
  PRACTICE_MAX_SECONDS,
  PRACTICE_MIN_SECONDS,
  validateDuration,
} from '@/utils/practice'
import { formatDuration } from '@/utils/datetime'

/**
 * 开始练习（/practice/start）。
 *
 * 流程：我的课程 → 选连续知识点 → 校验 45–120 分钟 → 出题 → 跳作答页。
 * 状态全部放页面本地：练习是单人单次任务，放全局 store 反而容易串数据。
 */
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const courses = ref([])
const selectedCourseId = ref('')
const videos = ref([])
const selectedVideoIds = ref([])

const loading = ref(true)
const videosLoading = ref(false)
const creating = ref(false)
const loadError = ref('')
const loadNeedsPlatformLogin = ref(false)
const error = ref('')
const hint = ref('')
const videosNeedPlatformLogin = ref(false)

const inProgress = ref([])
const inProgressLoading = ref(true)

const showExistingDialog = ref(false)
const existingSession = ref(null)

let videoRequestId = 0

const currentCourse = computed(
  () => courses.value.find((course) => course.id === selectedCourseId.value) || null,
)

const selectedVideos = computed(() =>
  videos.value.filter((video) => selectedVideoIds.value.includes(video.video_id)),
)

const durationSeconds = computed(() =>
  selectedVideos.value.reduce((sum, video) => sum + Number(video.duration_seconds || 0), 0),
)

const validationMessage = computed(() => {
  if (videosLoading.value) return '正在加载知识点…'
  if (!currentCourse.value) return '请先选择课程'
  if (!videos.value.length) return '该课程暂无可用于出题的知识点'
  if (!selectedVideoIds.value.length) {
    const shortest = Math.min(...videos.value.map((video) => Number(video.duration_seconds || 0)))
    if (shortest > PRACTICE_MAX_SECONDS) return '单个知识点时长已超过 120 分钟，无法生成练习'
    return '请至少选择 1 个知识点'
  }
  const check = validateDuration(durationSeconds.value)
  if (check.reason === 'short') {
    return `累计时长不足 45 分钟（当前 ${formatDuration(durationSeconds.value)}）`
  }
  if (check.reason === 'long') {
    return `累计时长超过 120 分钟（当前 ${formatDuration(durationSeconds.value)}），请减少知识点后再出题`
  }
  return ''
})

const canCreate = computed(
  () =>
    !loading.value &&
    !videosLoading.value &&
    !inProgressLoading.value &&
    !creating.value &&
    Boolean(currentCourse.value) &&
    !validationMessage.value,
)

const durationLabel = computed(() => formatDuration(durationSeconds.value))
const reauthTarget = computed(() => ({
  name: 'login',
  query: { reauth: '1', redirect: route.fullPath },
}))

onMounted(async () => {
  setPracticeIdentity(auth.user)
  // 未完成查询失败不阻塞选课：练习服务未启动时页面仍可用。
  loadInProgress()
  await loadCourses()
})

async function loadInProgress() {
  inProgressLoading.value = true
  try {
    const result = await practiceApi.listInProgress()
    inProgress.value = result.items.filter((item) => item.session_type === 'practice')
  } catch {
    inProgress.value = []
  } finally {
    inProgressLoading.value = false
  }
}

async function loadCourses() {
  loading.value = true
  loadError.value = ''
  loadNeedsPlatformLogin.value = false
  try {
    courses.value = await courseSource.myCourses()
    if (!courses.value.length) {
      loadError.value = '当前账号还没有已购课程，请先在课程中心购买课程。'
      return
    }

    const queryCourseId = String(route.query.courseId || '')
    const preset = courses.value.find((course) => course.id === queryCourseId)
    await selectCourse(preset || courses.value[0])
  } catch (err) {
    loadNeedsPlatformLogin.value = isPlatformSessionExpired(err)
    loadError.value = err?.message || '课程加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function selectCourse(course) {
  if (creating.value || !course) return
  selectedCourseId.value = course.id
  await loadVideos(course.id)
}

async function loadVideos(courseId) {
  const seq = ++videoRequestId
  videosLoading.value = true
  videos.value = []
  selectedVideoIds.value = []
  hint.value = ''
  videosNeedPlatformLogin.value = false
  error.value = ''

  try {
    const items = await courseSource.videos(courseId)
    if (seq !== videoRequestId) return // 快速切换课程时丢弃迟到响应

    videos.value = items.filter(
      (video) =>
        video.video_id &&
        (String(video.course_document || '').trim() || String(video.summary || '').trim()),
    )

    if (!videos.value.length) {
      hint.value = '该课程暂无可用于出题的视频内容。'
      return
    }

    autoSelectVideos()
  } catch (err) {
    if (seq !== videoRequestId) return
    videosNeedPlatformLogin.value = isPlatformSessionExpired(err)
    hint.value = err?.message || '知识点加载失败，请稍后重试'
  } finally {
    if (seq === videoRequestId) videosLoading.value = false
  }
}

/** 按视频顺序自动累加到 45 分钟；不足则全选，让校验文案提示不足。 */
function autoSelectVideos() {
  const ids = []
  let total = 0
  for (const video of videos.value) {
    ids.push(video.video_id)
    total += Number(video.duration_seconds || 0)
    if (total >= PRACTICE_MIN_SECONDS) break
  }
  selectedVideoIds.value = ids
}

function clearSelection() {
  selectedVideoIds.value = []
}

function handleCreateClick() {
  if (!canCreate.value || !currentCourse.value) return

  if (inProgress.value.length) {
    existingSession.value = inProgress.value[0]
    showExistingDialog.value = true
    return
  }

  createNewPractice()
}

function continueExisting() {
  const session = existingSession.value
  showExistingDialog.value = false
  if (session) router.push(`/practice/session/${session.practice_id}`)
}

async function restartPractice() {
  if (creating.value) return
  showExistingDialog.value = false
  await createNewPractice()
}

async function createNewPractice() {
  if (!canCreate.value || !currentCourse.value) return

  const courseId = String(currentCourse.value.id || '')
  const courseTitle = String(currentCourse.value.title || '')
  if (!courseId || !courseTitle) {
    error.value = '课程信息不完整，请刷新后重试'
    return
  }

  creating.value = true
  error.value = ''

  try {
    await ensurePracticeToken({ identity: auth.user })

    const created = await practiceApi.createSession({
      session_type: 'practice',
      course_id: courseId,
      course_title: courseTitle,
      chapter_id: selectedVideos.value[0]?.chapter_id || null,
      videos: selectedVideos.value.map((video) => ({
        video_id: video.video_id,
        chapter_id: video.chapter_id,
        title: video.title,
        duration_seconds: video.duration_seconds,
        course_document: video.course_document,
        summary: video.summary,
      })),
    })

    if (created.warnings.length) {
      sessionStorage.setItem(
        `practice-warnings:${created.practice_id}`,
        JSON.stringify(created.warnings),
      )
    }

    inProgress.value.forEach((session) => clearDraft(session.practice_id))
    router.push(`/practice/session/${created.practice_id}`)
  } catch (err) {
    error.value = readableCreateError(err)
  } finally {
    creating.value = false
  }
}

/**
 * 出题失败文案：429/502/503/超时各有不同处置。
 * 超时**不自动重试**，因为服务端可能已创建并扣了额度。
 */
function readableCreateError(err) {
  if (err?.status === 429 || err?.code === 'QUOTA_EXCEEDED') {
    return '今日自主练习次数已用完（每天 2 次），可继续之前的练习或明天再试。'
  }
  if (err?.status === 503 || err?.code === 'PRACTICE_UNAVAILABLE') {
    return '练习服务尚未完成装配，请联系管理员。'
  }
  if (err?.code === 'COURSE_CONTENT_UNAVAILABLE') {
    return '课程内容暂时不可用，请稍后重试或更换课程。'
  }
  if (err?.status === 502) {
    return '出题模型暂时不可用，本次没有生成，请稍后重试。'
  }
  if (err?.code === 'TIMEOUT') {
    return '出题可能仍在进行，请稍后刷新本页查看「继续上次练习」或到记录页确认，避免重复消耗每日额度。'
  }
  if (err?.code === 'PRACTICE_TOKEN_UNAVAILABLE') {
    return err.message
  }
  return err?.message || '出题失败，请稍后重试'
}
</script>

<template>
  <section class="page practice">
    <header class="head">
      <div>
        <h1 class="head__title">开始练习</h1>
        <p class="head__desc">选择课程和知识点，一键生成练习题</p>
      </div>
      <PracticeTabs />
    </header>

    <section v-if="inProgress.length" class="resume">
      <div class="resume__text">
        <p class="resume__title">继续上次练习</p>
        <p class="resume__sub">未提交的作答会自动保存在当前浏览器</p>
        <p class="resume__meta">
          {{ inProgress[0].course_title || '未命名课程' }} ·
          {{ inProgress[0].question_count }} 题
        </p>
      </div>
      <RouterLink class="btn" :to="`/practice/session/${inProgress[0].practice_id}`">
        继续作答
      </RouterLink>
    </section>

    <p v-if="loadError" class="alert" role="alert">
      {{ loadError }}
      <RouterLink v-if="loadNeedsPlatformLogin" :to="reauthTarget" class="link">
        重新登录
      </RouterLink>
      <RouterLink v-else to="/learning" class="link">去课程中心</RouterLink>
    </p>

    <template v-else>
      <section class="block">
        <h2 class="block__title"><span class="block__step">①</span> 选择模块</h2>
        <p v-if="loading" class="muted">正在加载课程…</p>
        <CoursePicker
          v-else
          :courses="courses"
          :model-value="selectedCourseId"
          :disabled="creating"
          @update:model-value="(id) => selectCourse(courses.find((course) => course.id === id))"
        />
      </section>

      <section class="block">
        <h2 class="block__title"><span class="block__step">②</span> 选择知识点</h2>
        <p class="block__tip">知识点需连续选择：点击起始项和结束项即可选中整段区间。</p>

        <p v-if="videosLoading" class="muted">正在加载知识点…</p>
        <p v-else-if="!videos.length" class="muted">
          {{ hint || '该课程暂无可用于出题的知识点' }}
          <RouterLink v-if="videosNeedPlatformLogin" :to="reauthTarget" class="link">
            重新登录
          </RouterLink>
        </p>
        <KnowledgePointPicker
          v-else
          v-model="selectedVideoIds"
          :videos="videos"
          :disabled="creating"
        />

        <div v-if="videos.length" class="summary">
          <span class="summary__text">
            已选 {{ selectedVideoIds.length }} 个知识点，总时长约 {{ durationLabel }}
          </span>
          <span class="summary__rule">需 45–120 分钟</span>
          <button type="button" class="link" :disabled="creating" @click="clearSelection">清空</button>
        </div>

        <p v-if="validationMessage && !videosLoading" class="summary__hint" role="status">
          {{ validationMessage }}
        </p>
      </section>

      <p v-if="error" class="alert" role="alert">{{ error }}</p>

      <footer class="foot">
        <button
          type="button"
          class="btn btn--primary foot__btn"
          :disabled="!canCreate"
          @click="handleCreateClick"
        >
          {{ creating ? '正在出题…' : '出题' }}
        </button>
      </footer>
    </template>

    <ExistingSessionDialog
      v-model="showExistingDialog"
      :session="existingSession"
      kind="practice"
      :creating="creating"
      @continue="continueExisting"
      @restart="restartPractice"
      @closed="existingSession = null"
    />
  </section>
</template>

<style scoped>
.practice {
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
  letter-spacing: -0.01em;
}

.head__desc {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}

.resume {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-4);
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-left: 3px solid var(--brand-600);
  border-radius: var(--radius);
  background: var(--surface);
  flex-wrap: wrap;
}

.resume__title {
  font-size: 14px;
  font-weight: 600;
}

.resume__sub {
  font-size: 12px;
  color: var(--text-faint);
}

.resume__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.block {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.block__title {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 15px;
  font-weight: 650;
  margin-bottom: var(--sp-3);
}

.block__step {
  color: var(--brand-600);
}

.block__tip {
  margin-top: calc(var(--sp-3) * -1 + 6px);
  margin-bottom: var(--sp-3);
  font-size: 12px;
  color: var(--text-faint);
}

.summary {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  margin-top: var(--sp-3);
  padding-top: var(--sp-3);
  border-top: 1px dashed var(--border);
  font-size: 13px;
  flex-wrap: wrap;
}

.summary__text {
  font-weight: 550;
}

.summary__rule {
  font-size: 12px;
  color: var(--text-faint);
}

.summary__hint {
  margin-top: var(--sp-2);
  font-size: 12px;
  color: var(--warning-600);
}

.muted {
  font-size: 13px;
  color: var(--text-muted);
}

.alert {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: var(--sp-2);
}

.link {
  border: none;
  background: none;
  padding: 0;
  color: var(--brand-600);
  font-size: 12px;
  text-decoration: underline;
  cursor: pointer;
}

.foot {
  display: flex;
  justify-content: center;
}

.foot__btn {
  min-width: 160px;
}
</style>
