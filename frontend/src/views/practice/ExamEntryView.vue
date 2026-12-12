<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { courseSource, ensurePracticeToken, practiceApi, setPracticeIdentity } from '@/api'
import CoursePicker from '@/components/practice/CoursePicker.vue'
import ExistingSessionDialog from '@/components/practice/ExistingSessionDialog.vue'
import PracticeTabs from '@/components/practice/PracticeTabs.vue'
import { useAuthStore } from '@/stores'
import { clearDraft } from '@/utils/practiceDraft'

/**
 * 章节考试入口（/exam）。
 *
 * 与自主练习的差别：
 * - 不需要选知识点，直接读**整门课程全部非空摘要**出题；
 * - 只提交 summary，不传 course_document（考试以摘要为准）；
 * - 生成耗时 1–2 分钟，期间必须明确告知用户不要关闭页面。
 */
const router = useRouter()
const auth = useAuthStore()

const courses = ref([])
const selectedCourseId = ref('')
const loading = ref(true)
const creating = ref(false)
const loadError = ref('')
const error = ref('')

const inProgress = ref([])
const showExistingDialog = ref(false)
const existingSession = ref(null)

const currentCourse = computed(
  () => courses.value.find((course) => course.id === selectedCourseId.value) || null,
)

onMounted(async () => {
  setPracticeIdentity(auth.user)
  await Promise.all([loadCourses(), loadInProgress()])
})

async function loadCourses() {
  loading.value = true
  loadError.value = ''
  try {
    courses.value = await courseSource.myCourses()
    if (!courses.value.length) {
      loadError.value = '当前账号还没有已购课程，无法生成章节考试。'
      return
    }
    selectedCourseId.value = courses.value[0].id
  } catch (err) {
    loadError.value = err?.message || '课程加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function loadInProgress() {
  try {
    const result = await practiceApi.listInProgress()
    inProgress.value = result.items.filter((item) => item.session_type === 'chapter_exam')
  } catch {
    inProgress.value = []
  }
}

function selectCourse(id) {
  if (creating.value) return
  selectedCourseId.value = id
}

function handleStart() {
  if (!currentCourse.value || creating.value) return
  if (inProgress.value.length) {
    existingSession.value = inProgress.value[0]
    showExistingDialog.value = true
    return
  }
  createExam()
}

function continueExisting() {
  const session = existingSession.value
  showExistingDialog.value = false
  if (session) router.push(`/exam/session/${session.practice_id}`)
}

async function restartExam() {
  if (creating.value) return
  showExistingDialog.value = false
  await createExam()
}

async function createExam() {
  const course = currentCourse.value
  if (!course) return

  const courseId = String(course.id || '')
  const courseTitle = String(course.title || '')
  if (!courseId || !courseTitle) {
    error.value = '课程信息不完整，请刷新后重试'
    return
  }

  creating.value = true
  error.value = ''

  try {
    await ensurePracticeToken({ identity: auth.user })

    // 读取全部视频，按摘要过滤；全部为空则不发创建请求。
    const videos = await courseSource.videos(courseId)
    const withSummary = videos.filter(
      (video) => video.video_id && String(video.summary || '').trim(),
    )
    if (!withSummary.length) {
      error.value = '该模块没有可用于出题的视频摘要，暂时无法生成章节考试。'
      return
    }

    const created = await practiceApi.createSession({
      session_type: 'chapter_exam',
      course_id: courseId,
      course_title: courseTitle,
      chapter_id: withSummary[0]?.chapter_id || null,
      videos: withSummary.map((video) => ({
        video_id: video.video_id,
        chapter_id: video.chapter_id,
        title: video.title,
        duration_seconds: video.duration_seconds,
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
    router.push(`/exam/session/${created.practice_id}`)
  } catch (err) {
    error.value = readableError(err)
  } finally {
    creating.value = false
  }
}

function readableError(err) {
  if (err?.status === 429 || err?.code === 'QUOTA_EXCEEDED') {
    return '今日章节考试次数已用完（每天 1 次），可明天再试或继续之前的考试。'
  }
  if (err?.status === 503 || err?.code === 'PRACTICE_UNAVAILABLE') {
    return '练习服务尚未完成装配，请联系管理员。'
  }
  if (err?.code === 'COURSE_CONTENT_UNAVAILABLE') {
    return '课程内容暂时不可用，请稍后重试或更换课程。'
  }
  if (err?.status === 502) {
    return '出题模型暂时不可用，本次试卷没有生成，请稍后重试。'
  }
  if (err?.code === 'TIMEOUT') {
    return '出题可能仍在进行，请稍后刷新本页查看「继续上次考试」，避免重复消耗额度。'
  }
  return err?.message || '生成失败，请稍后重试'
}
</script>

<template>
  <section class="page exam">
    <header class="head">
      <div>
        <h1 class="head__title">章节考试</h1>
        <p class="head__desc">先选择模块，再根据该模块全部视频摘要生成整套试卷</p>
      </div>
      <PracticeTabs />
    </header>

    <section v-if="inProgress.length" class="resume">
      <div>
        <p class="resume__title">继续上次考试</p>
        <p class="resume__meta">
          {{ inProgress[0].course_title || '未命名课程' }} · {{ inProgress[0].question_count }} 题
        </p>
      </div>
      <RouterLink class="btn" :to="`/exam/session/${inProgress[0].practice_id}`">继续作答</RouterLink>
    </section>

    <p v-if="loadError" class="alert" role="alert">{{ loadError }}</p>

    <template v-else>
      <section class="block">
        <h2 class="block__title"><span class="block__step">①</span> 选择模块</h2>
        <p v-if="loading" class="muted">正在加载课程模块…</p>
        <CoursePicker
          v-else
          :courses="courses"
          :model-value="selectedCourseId"
          :disabled="creating"
          @update:model-value="selectCourse"
        />
      </section>

      <section class="block">
        <p class="block__course">{{ currentCourse?.title || '尚未选择课程' }}</p>
        <p class="block__desc">将生成 20 道不定项选择、5 道论述、1 道场景分析（代码题按代码块门禁决定）</p>
        <p v-if="creating" class="block__wait" role="status">
          正在根据课程摘要生成试卷，预计 1–2 分钟，请不要关闭页面。
        </p>
        <p v-if="error" class="alert" role="alert">{{ error }}</p>
        <button
          type="button"
          class="btn btn--primary block__btn"
          :disabled="!currentCourse || creating"
          @click="handleStart"
        >
          {{ creating ? '正在生成…' : '开始考试' }}
        </button>
      </section>
    </template>

    <ExistingSessionDialog
      v-model="showExistingDialog"
      :session="existingSession"
      kind="chapter_exam"
      :creating="creating"
      @continue="continueExisting"
      @restart="restartExam"
      @closed="existingSession = null"
    />
  </section>
</template>

<style scoped>
.exam {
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

.resume {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-4);
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-left: 3px solid var(--warning-600);
  border-radius: var(--radius);
  background: var(--surface);
  flex-wrap: wrap;
}

.resume__title {
  font-size: 14px;
  font-weight: 600;
}

.resume__meta {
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

.block__course {
  font-size: 14px;
  font-weight: 600;
}

.block__desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.block__wait {
  margin-top: var(--sp-2);
  font-size: 12px;
  color: var(--warning-600);
  background: var(--warning-100);
  border-radius: var(--radius-sm);
  padding: var(--sp-2) var(--sp-3);
}

.block__btn {
  margin-top: var(--sp-3);
  min-width: 140px;
}

.muted {
  font-size: 13px;
  color: var(--text-muted);
}

.alert {
  margin-top: var(--sp-2);
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
}
</style>
