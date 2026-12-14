<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { practiceApi, setPracticeIdentity } from '@/api'
import PracticeTabs from '@/components/practice/PracticeTabs.vue'
import Pagination from '@/components/ui/Pagination.vue'
import { useAuthStore } from '@/stores'
import { formatDateTime } from '@/utils/datetime'
import { formatScore } from '@/utils/practice'

/**
 * 历史记录（练习 / 考试共用，按路由 meta.sessionType 固定类型）。
 *
 * 必须服务端按类型过滤 + 分页：不要拉全量再前端筛，
 * 否则记录一多就会既慢又不准。
 */
const route = useRoute()
const auth = useAuthStore()

const sessions = ref([])
const page = ref(1)
const pageSize = 20
const total = ref(0)
const loading = ref(true)
const error = ref('')

const fixedType = computed(() =>
  route.meta?.sessionType === 'chapter_exam' ? 'chapter_exam' : 'practice',
)
const isExam = computed(() => fixedType.value === 'chapter_exam')
const title = computed(() => (isExam.value ? '考试记录' : '练习记录'))

onMounted(() => {
  setPracticeIdentity(auth.user)
  load()
})

// 同一组件在练习/考试路由间复用时，重置页码并重新加载。
watch(fixedType, () => {
  page.value = 1
  load()
})

async function load() {
  loading.value = true
  error.value = ''

  try {
    const result = await practiceApi.listSessions({
      sessionType: fixedType.value,
      page: page.value,
      pageSize,
    })
    sessions.value = result.items
    total.value = result.total
  } catch (err) {
    error.value = err?.message || '加载失败，请稍后重试'
    sessions.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function changePage(next) {
  page.value = next
  load()
}

function resultLink(session) {
  const base = session.session_type === 'chapter_exam' ? '/exam/result' : '/practice/result'
  return `${base}/${session.practice_id}`
}
</script>

<template>
  <section class="page history">
    <header class="head">
      <div>
        <h1 class="head__title">{{ title }}</h1>
        <p class="head__desc">
          查看已提交的{{ isExam ? '章节考试' : '自主练习' }}成绩与逐题回顾
        </p>
      </div>
      <div class="head__side">
        <PracticeTabs />
        <RouterLink class="btn btn--primary" :to="isExam ? '/exam' : '/practice/start'">
          {{ isExam ? '开始考试' : '开始练习' }}
        </RouterLink>
      </div>
    </header>

    <p v-if="loading" class="state">正在加载{{ isExam ? '考试' : '练习' }}记录…</p>

    <div v-else-if="error" class="state state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>

    <div v-else-if="!sessions.length" class="state">
      <p>还没有已提交的{{ isExam ? '章节考试' : '自主练习' }}记录。</p>
      <RouterLink class="btn btn--primary" :to="isExam ? '/exam' : '/practice/start'">
        {{ isExam ? '去开始考试' : '去开始练习' }}
      </RouterLink>
    </div>

    <template v-else>
      <ul class="rows">
        <li v-for="session in sessions" :key="session.practice_id" class="row">
          <span class="row__dot" :class="{ 'is-exam': session.session_type === 'chapter_exam' }" />
          <div class="row__main">
            <p class="row__title">{{ session.course_title || '未命名课程' }}</p>
            <p class="row__meta">
              {{ session.session_type === 'chapter_exam' ? '章节考试' : '自主练习' }} ·
              {{ session.question_count }} 题 · 答对 {{ session.correct_count }}/{{ session.question_count }} ·
              {{ formatDateTime(session.submitted_at) || '—' }}
            </p>
          </div>
          <p class="row__score">
            {{ formatScore(session.total_score) }} / {{ formatScore(session.full_score) }}
          </p>
          <RouterLink class="btn" :to="resultLink(session)">查看结果</RouterLink>
        </li>
      </ul>

      <Pagination
        v-if="total > pageSize"
        :page="page"
        :page-size="pageSize"
        :total="total"
        :disabled="loading"
        @update:page="changePage"
      />
    </template>
  </section>
</template>

<style scoped>
.history {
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

.head__side {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  flex-wrap: wrap;
}

.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.row {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
}

.row__dot {
  flex: 0 0 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brand-600);
}

.row__dot.is-exam {
  background: var(--warning-600);
}

.row__main {
  flex: 1;
  min-width: 0;
}

.row__title {
  font-size: 14px;
  font-weight: 550;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__meta {
  font-size: 12px;
  color: var(--text-faint);
}

.row__score {
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sp-3);
  padding: var(--sp-5);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-muted);
}

.state--error {
  color: var(--danger-600);
}

@media (max-width: 768px) {
  .row {
    flex-wrap: wrap;
  }

  .row__score {
    margin-left: auto;
  }
}
</style>
