<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { analyticsApi } from '@/api'
import TrendChart from '@/components/analytics/TrendChart.vue'
import { useAuthStore } from '@/stores'
import { formatDateTime } from '@/utils/datetime'

/**
 * 学情分析（learning_analytics）。
 *
 * 三条展示规则直接来自接口约定：
 * - `accuracy` 是 0~1 小数，展示成 62.5% 而不是 0.625%；
 * - `chapter_title` 恒为 null，降级成「章节 ch_02」，不显示 null；
 * - 没有数据就显示「暂无数据」，不显示 0%（0% 会让学生以为自己全错）。
 */
const auth = useAuthStore()

const profile = ref(null)
const trend = ref(null)
const weaknesses = ref(null)

const loading = ref(true)
const profileError = ref('')
const trendError = ref('')
const weaknessError = ref('')

/** 学情只允许看本人：student_id 取自登录态，由后端再校验一次。 */
const studentId = computed(
  () => String(auth.user?.userId || auth.user?.externalId || auth.user?.id || 'me'),
)

onMounted(load)

async function load() {
  loading.value = true
  profileError.value = ''
  trendError.value = ''
  weaknessError.value = ''

  const [profileResult, trendResult, weaknessResult] = await Promise.allSettled([
    analyticsApi.profile(studentId.value),
    analyticsApi.trend(studentId.value),
    analyticsApi.weaknesses(studentId.value),
  ])

  if (profileResult.status === 'fulfilled') profile.value = profileResult.value
  else profileError.value = profileResult.reason?.message || '画像加载失败'

  if (trendResult.status === 'fulfilled') trend.value = trendResult.value
  else trendError.value = trendResult.reason?.message || '趋势加载失败'

  if (weaknessResult.status === 'fulfilled') weaknesses.value = weaknessResult.value
  else weaknessError.value = weaknessResult.reason?.message || '薄弱点加载失败'

  loading.value = false
}

/** 0~1 比例 → 百分比文案；null 显示「—」。 */
function percent(value) {
  if (value === null || value === undefined) return '—'
  const num = Number(value) * 100
  if (!Number.isFinite(num)) return '—'
  return `${num % 1 === 0 ? num : num.toFixed(1)}%`
}

/** 章节标题缺失时用 ID 兜底，绝不显示 null。 */
function chapterLabel(item) {
  return item.chapter_title || `章节 ${item.chapter_id}`
}

const hasTrend = computed(() => Boolean(trend.value?.points?.length))
</script>

<template>
  <section class="page analytics">
    <header class="head">
      <div>
        <h1 class="head__title">学情分析</h1>
        <p class="head__desc">基于你的练习与考试作答统计，没有数据时不会用 0% 填充。</p>
      </div>
      <RouterLink class="btn btn--ghost" to="/practice/history">去练习记录</RouterLink>
    </header>

    <!-- 画像 -->
    <section class="grid">
      <article class="card">
        <p class="card__label">总体正确率</p>
        <p class="card__value">
          {{ loading ? '…' : profileError ? '—' : percent(profile?.accuracy) }}
        </p>
        <p class="card__hint">客观题作答统计</p>
      </article>

      <article class="card">
        <p class="card__label">主观题平均分</p>
        <p class="card__value">
          {{ loading ? '…' : profileError ? '—' : (profile?.subjective_avg ?? '—') }}
        </p>
        <p class="card__hint">满分 10 分制</p>
      </article>

      <article class="card">
        <p class="card__label">最近活跃</p>
        <p class="card__value card__value--sm">
          {{ loading ? '…' : profileError ? '—' : (formatDateTime(profile?.last_active_at) || '暂无记录') }}
        </p>
        <p class="card__hint">最后一次作答时间</p>
      </article>
    </section>

    <p v-if="profileError" class="alert" role="alert">{{ profileError }}</p>

    <!-- 趋势 -->
    <section class="panel">
      <header class="panel__head">
        <h2 class="panel__title">掌握度趋势</h2>
        <span class="panel__hint">缺失日期不补点、不连线</span>
      </header>

      <p v-if="trendError" class="alert" role="alert">{{ trendError }}</p>
      <p v-else-if="loading" class="state">正在加载趋势…</p>
      <p v-else-if="!hasTrend" class="state">暂无数据，完成一次练习或考试后这里会出现趋势。</p>
      <TrendChart v-else :points="trend.points" />
    </section>

    <!-- 薄弱点 -->
    <section class="panel">
      <header class="panel__head">
        <h2 class="panel__title">薄弱点与建议</h2>
      </header>

      <p v-if="weaknessError" class="alert" role="alert">{{ weaknessError }}</p>
      <p v-else-if="loading" class="state">正在加载薄弱点…</p>
      <p v-else-if="!weaknesses?.items?.length" class="state">
        暂无数据，暂时没有需要重点复习的章节。
      </p>
      <ul v-else class="weak">
        <li v-for="item in weaknesses.items" :key="item.chapter_id" class="weak__item">
          <div class="weak__head">
            <span class="weak__chapter">{{ chapterLabel(item) }}</span>
            <span class="weak__rate">正确率 {{ percent(item.accuracy) }}</span>
          </div>
          <p class="weak__reason">{{ item.reason }}</p>
          <div v-if="item.actions.length" class="weak__actions">
            <RouterLink
              v-for="action in item.actions"
              :key="`${action.type}-${action.target}`"
              class="btn btn--ghost weak__action"
              :to="action.type === 'practice' ? '/practice/start' : '/practice/history'"
            >
              {{ action.description }}
            </RouterLink>
          </div>
        </li>
      </ul>
    </section>
  </section>
</template>

<style scoped>
.analytics {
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

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--sp-3);
}

.card {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.card__label {
  font-size: 12px;
  color: var(--text-muted);
}

.card__value {
  margin-top: var(--sp-1);
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}

.card__value--sm {
  font-size: 16px;
  font-weight: 600;
}

.card__hint {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-faint);
}

.panel {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.panel__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--sp-2);
  margin-bottom: var(--sp-3);
}

.panel__title {
  font-size: 15px;
  font-weight: 650;
}

.panel__hint {
  font-size: 11px;
  color: var(--text-faint);
}

.state {
  font-size: 13px;
  color: var(--text-muted);
}

.alert {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
}

.weak {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.weak__item {
  padding: var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.weak__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--sp-2);
}

.weak__chapter {
  font-size: 14px;
  font-weight: 600;
}

.weak__rate {
  font-size: 12px;
  color: var(--warning-600);
}

.weak__reason {
  margin-top: var(--sp-1);
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.7;
}

.weak__actions {
  margin-top: var(--sp-2);
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
}

.weak__action {
  height: 32px;
  font-size: 12px;
}
</style>
