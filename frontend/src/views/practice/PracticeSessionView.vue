<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { practiceApi, setPracticeIdentity } from '@/api'
import QuestionSheet from '@/components/practice/QuestionSheet.vue'
import { useAuthStore } from '@/stores'
import { clearDraft } from '@/utils/practiceDraft'

/**
 * 作答页（自主练习 / 章节考试共用）。
 *
 * 规则：
 * - 未提交才会渲染题目；已提交直接跳结果页，绝不在这里露出答案；
 * - 提交包含全部题目，未作答传空结构；提交幂等，可安全重试；
 * - 提交成功后清本地草稿再跳转。
 */
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const detail = ref(null)
const warnings = ref([])
const loading = ref(true)
const loadError = ref('')
const submitting = ref(false)
const submitError = ref('')
const sheetRef = ref(null)

const practiceId = computed(() => String(route.params.practiceId || ''))
const isExam = computed(() => detail.value?.session_type === 'chapter_exam')
const title = computed(() => (isExam.value ? '章节考试' : '自主练习'))

onMounted(async () => {
  setPracticeIdentity(auth.user)
  await load()
})

async function load() {
  loading.value = true
  loadError.value = ''

  try {
    const data = await practiceApi.getSessionDetail(practiceId.value)

    if (data.status === 'submitted') {
      // 已提交：直接去结果页，避免提前看到答案。
      goResult(data.session_type)
      return
    }

    detail.value = data
    warnings.value = readWarnings(practiceId.value)
  } catch (error) {
    loadError.value = readableError(error)
  } finally {
    loading.value = false
  }
}

function readWarnings(id) {
  try {
    const raw = sessionStorage.getItem(`practice-warnings:${id}`)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function goResult(sessionType) {
  const type = sessionType || detail.value?.session_type
  const base = type === 'chapter_exam' ? '/exam/result' : '/practice/result'
  router.replace(`${base}/${practiceId.value}`)
}

async function onSubmit(answers) {
  if (submitting.value) return
  submitting.value = true
  submitError.value = ''

  try {
    await practiceApi.submitAnswers(practiceId.value, answers)
    clearDraft(practiceId.value)
    sheetRef.value?.clearLocalDraft()
    sessionStorage.removeItem(`practice-warnings:${practiceId.value}`)
    goResult()
  } catch (error) {
    submitError.value = readableSubmitError(error)
  } finally {
    submitting.value = false
  }
}

function readableSubmitError(error) {
  if (error?.status === 404) {
    return '该练习已被新的练习替换，本次提交未生效。'
  }
  if (error?.status === 502) {
    return '判分服务返回结果异常，本次提交未完成，请稍后重试。'
  }
  if (error?.code === 'TIMEOUT') {
    return '判分可能仍在进行，可稍后重试；重复提交不会重复判分。'
  }
  if (error?.status === 422) {
    return error?.message || '作答格式有误，请检查后重试。'
  }
  if (error?.status === 401 || error?.code === 'UNAUTHORIZED') {
    return '练习服务登录已失效，请重新登录或刷新页面。'
  }
  return error?.message || '提交失败，请稍后重试'
}

function readableError(error) {
  if (error?.status === 404) return '该练习不存在或已被新的练习替换，不能继续作答。'
  if (error?.status === 401 || error?.code === 'UNAUTHORIZED') {
    return '练习服务登录已失效，请重新登录或刷新页面。'
  }
  if (error?.status === 503) return '练习服务尚未完成装配，请联系管理员。'
  return error?.message || '加载失败，请稍后重试'
}
</script>

<template>
  <section class="page session">
    <p v-if="loading" class="state">正在加载题目…</p>

    <div v-else-if="loadError" class="state state--error" role="alert">
      <p>{{ loadError }}</p>
      <div class="state__actions">
        <RouterLink class="btn" :to="isExam ? '/exam' : '/practice/start'">返回开始页</RouterLink>
        <RouterLink class="btn btn--ghost" :to="isExam ? '/exam/history' : '/practice/history'">
          查看记录
        </RouterLink>
      </div>
    </div>

    <template v-else-if="detail">
      <header class="head">
        <div>
          <p class="head__eyebrow">{{ title }}</p>
          <h1 class="head__title">{{ detail.course_title || '未命名课程' }}</h1>
          <p class="head__meta">
            共 {{ detail.question_count }} 题 · 满分 {{ detail.full_score }} 分
          </p>
        </div>
        <RouterLink class="btn btn--ghost" :to="isExam ? '/exam' : '/practice/start'">
          返回
        </RouterLink>
      </header>

      <p v-if="submitError" class="alert" role="alert">{{ submitError }}</p>

      <QuestionSheet
        ref="sheetRef"
        :detail="detail"
        :raw-warnings="warnings"
        :submitting="submitting"
        @submit="onSubmit"
      />
    </template>
  </section>
</template>

<style scoped>
.session {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
  max-width: 900px;
  padding-bottom: var(--sp-7);
}

.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sp-4);
}

.head__eyebrow {
  font-size: 12px;
  color: var(--brand-600);
  font-weight: 600;
}

.head__title {
  font-size: 20px;
  font-weight: 700;
  line-height: 1.35;
}

.head__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.state {
  padding: var(--sp-5);
  color: var(--text-muted);
  font-size: 13px;
}

.state--error {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  color: var(--danger-600);
}

.state__actions {
  display: flex;
  gap: var(--sp-2);
}

.alert {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
}
</style>
