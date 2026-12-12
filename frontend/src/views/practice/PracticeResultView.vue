<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { practiceApi, setPracticeIdentity } from '@/api'
import QuestionReview from '@/components/practice/QuestionReview.vue'
import ScoreBanner from '@/components/practice/ScoreBanner.vue'
import { useAuthStore } from '@/stores'
import { clearDraft } from '@/utils/practiceDraft'
import { formatRate, gradedRate, overallRate } from '@/utils/practice'

/**
 * 结果 / 回顾页（练习与考试共用）。
 *
 * 关键口径：
 * - total_score 为 null（全部待复核）时显示「—」，不显示 0 分；
 * - 有 manual_review 时得分率按「已判分题目」计算，否则分母会含未判满分，分数被低估；
 * - 未提交会话访问本页直接跳作答页，不泄露答案。
 */
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const detail = ref(null)
const loading = ref(true)
const loadError = ref('')

const practiceId = computed(() => String(route.params.practiceId || ''))
const isExam = computed(() => detail.value?.session_type === 'chapter_exam')
const title = computed(() => (isExam.value ? '考试回顾' : '练习回顾'))

const questions = computed(() => detail.value?.questions || [])

const manualCount = computed(
  () => questions.value.filter((question) => question.grading_status === 'manual_review').length,
)

const rate = computed(() => {
  if (!detail.value) return null
  if (manualCount.value > 0) return gradedRate(questions.value)
  return overallRate(detail.value.total_score, detail.value.full_score)
})

const rateLabel = computed(() => formatRate(rate.value))
const ratePrefix = computed(() => (manualCount.value > 0 ? '已判分题目得分率' : '得分率'))

onMounted(async () => {
  setPracticeIdentity(auth.user)
  await load()
})

async function load() {
  loading.value = true
  loadError.value = ''

  try {
    const data = await practiceApi.getSessionDetail(practiceId.value)

    if (data.status === 'in_progress') {
      const base = data.session_type === 'chapter_exam' ? '/exam/session' : '/practice/session'
      router.replace(`${base}/${practiceId.value}`)
      return
    }

    detail.value = data
    clearDraft(practiceId.value)
  } catch (error) {
    if (error?.status === 404) {
      loadError.value = '结果不存在，或不属于当前登录账号。'
    } else if (error?.status === 401 || error?.code === 'UNAUTHORIZED') {
      loadError.value = '练习服务登录已失效，请重新登录或刷新页面。'
    } else {
      loadError.value = error?.message || '加载失败，请稍后重试'
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <section class="page result">
    <p v-if="loading" class="state">正在加载成绩…</p>

    <div v-else-if="loadError" class="state state--error" role="alert">
      <p>{{ loadError }}</p>
      <RouterLink class="btn" :to="isExam ? '/exam/history' : '/practice/history'">
        返回{{ isExam ? '考试' : '练习' }}记录
      </RouterLink>
    </div>

    <template v-else-if="detail">
      <header class="head">
        <div>
          <p class="head__eyebrow">{{ title }}</p>
          <h1 class="head__title">{{ detail.course_title || '未命名课程' }}</h1>
        </div>
        <RouterLink class="btn btn--ghost" :to="isExam ? '/exam/history' : '/practice/history'">
          返回记录
        </RouterLink>
      </header>

      <ScoreBanner
        :total-score="detail.total_score"
        :full-score="detail.full_score"
        :submitted-at="detail.submitted_at"
        :question-count="detail.question_count"
        :correct-count="detail.correct_count"
        :rate-label="rateLabel"
        :rate-prefix="ratePrefix"
      />

      <p v-if="manualCount > 0" class="manual" role="status">
        有 {{ manualCount }} 道主观题因模型异常转入人工复核；这些题不计 0 分，总分只累计已判分题目。
      </p>

      <section class="list">
        <QuestionReview
          v-for="(question, index) in questions"
          :key="question.question_id"
          :question="question"
          :index="index + 1"
        />
      </section>

      <footer class="foot">
        <RouterLink class="btn btn--primary" :to="isExam ? '/exam' : '/practice/start'">
          {{ isExam ? '再考一次' : '再练一次' }}
        </RouterLink>
        <RouterLink class="btn" :to="isExam ? '/exam/history' : '/practice/history'">
          返回{{ isExam ? '考试' : '练习' }}记录
        </RouterLink>
      </footer>
    </template>
  </section>
</template>

<style scoped>
.result {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
  max-width: 920px;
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
  font-weight: 600;
  color: var(--brand-600);
}

.head__title {
  font-size: 20px;
  font-weight: 700;
  line-height: 1.35;
}

.manual {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--warning-100);
  color: var(--warning-600);
  font-size: 12px;
  line-height: 1.7;
}

.list {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.foot {
  display: flex;
  gap: var(--sp-2);
}

.state {
  padding: var(--sp-5);
  font-size: 13px;
  color: var(--text-muted);
}

.state--error {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  color: var(--danger-600);
  align-items: flex-start;
}
</style>
