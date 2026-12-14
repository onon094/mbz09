<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { analyticsApi } from '@/api'
import TrendChart from '@/components/analytics/TrendChart.vue'
import { useAuthStore } from '@/stores'
import { formatDateTime } from '@/utils/datetime'
import { fixed2, percent2 as percent } from '@/utils/format'

/**
 * 学情分析（learning_analytics）。
 *
 * 三条展示规则直接来自接口约定：
 * - `accuracy` 是 0~1 小数，展示成 62.50% 而不是 0.625%（D10：统一 2 位小数）；
 * - `chapter_title` 由后端调老师平台 `getChapterVideo` 解析成真实章节名（D04 已闭环）；
 *   平台取不到时降级成「未命名章节」，不显示雪花编号、不显示 null；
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

/**
 * 章节名来自老师平台 `getChapterVideo`（后端已解析成 `chapter_title`）。
 * 仍未解析出来时统一显示「未命名章节」——**不再暴露雪花编号**，编号对老师没有意义。
 */
function chapterLabel(item) {
  return item.chapter_title || '未命名章节'
}

const hasTrend = computed(() => Boolean(trend.value?.points?.length))

/** 分章节明细（后端已按作答量倒序）。 */
const chapters = computed(() => profile.value?.chapters ?? [])

/** 正确率越低越显眼：<50% 标红、<70% 标橙，其余用中性色。 */
function rateTone(rate) {
  if (rate === null || rate === undefined) return 'muted'
  if (rate < 0.5) return 'danger'
  if (rate < 0.7) return 'warning'
  return 'ok'
}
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
          {{ loading ? '…' : profileError ? '—' : fixed2(profile?.subjective_avg) }}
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

    <!-- 分章节掌握度（FR-022 章节视角） -->
    <section class="panel">
      <header class="panel__head">
        <h2 class="panel__title">分章节掌握度</h2>
        <span class="panel__hint">只统计有章节归属且已判分的作答</span>
      </header>

      <p v-if="loading" class="state">正在加载章节…</p>
      <p v-else-if="profileError" class="state">章节数据暂不可用（画像接口未返回）。</p>
      <p v-else-if="!chapters.length" class="state">暂无数据，完成一次练习后这里会按章节拆分。</p>
      <ul v-else class="chapters">
        <li v-for="item in chapters" :key="item.chapter_id" class="chapter">
          <span class="chapter__name">{{ chapterLabel(item) }}</span>
          <span class="chapter__bar" aria-hidden="true">
            <span
              class="chapter__bar-fill"
              :class="`chapter__bar-fill--${rateTone(item.accuracy)}`"
              :style="{ width: item.accuracy === null ? '0%' : `${Math.round(item.accuracy * 100)}%` }"
            />
          </span>
          <span class="chapter__rate" :class="`chapter__rate--${rateTone(item.accuracy)}`">
            {{ item.accuracy === null ? '—' : percent(item.accuracy) }}
          </span>
          <span class="chapter__count">{{ item.judged_correct }}/{{ item.judged_total }} 题</span>
        </li>
      </ul>
    </section>

    <!-- 趋势 -->
    <section class="panel">
      <header class="panel__head">
        <h2 class="panel__title">掌握度趋势</h2>
        <span class="panel__hint">缺失日期不补点、不连线</span>
      </header>

      <p v-if="trendError" class="alert" role="alert">{{ trendError }}</p>
      <p v-else-if="loading" class="state">正在加载趋势…</p>
      <p v-else-if="!hasTrend" class="state">暂无数据，完成一次练习或考试后这里会出现趋势。</p>
      <TrendChart v-else :series="trend.series" :dates="trend.dates" :points="trend.points" />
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
            <!-- 薄弱点是「练习/考试加权后的掌握度」，与上面按原始对错算的正确率口径不同，
                 所以这里不叫正确率，避免同一页出现两个都叫正确率却不相等的数字。 -->
            <span class="weak__rate">掌握度 {{ percent(item.accuracy) }}</span>
          </div>
          <p class="weak__reason">{{ item.reason }}</p>
          <ul v-if="item.wrong_questions?.length" class="weak__stems">
            <li v-for="stem in item.wrong_questions" :key="stem" class="weak__stem">{{ stem }}</li>
          </ul>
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

/* 分章节掌握度 */
.chapters {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.chapter {
  display: grid;
  grid-template-columns: minmax(160px, 1.4fr) minmax(120px, 2fr) 72px 88px;
  align-items: center;
  gap: var(--sp-3);
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.chapter__name {
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chapter__bar {
  height: 6px;
  border-radius: 999px;
  background: var(--border);
  overflow: hidden;
}

.chapter__bar-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--text-faint);
}

.chapter__bar-fill--danger {
  background: var(--danger-600);
}

.chapter__bar-fill--warning {
  background: var(--warning-600);
}

.chapter__bar-fill--ok {
  background: var(--success-600, #27ae60);
}

.chapter__rate {
  font-size: 13px;
  font-weight: 650;
  text-align: right;
}

.chapter__rate--danger {
  color: var(--danger-600);
}

.chapter__rate--warning {
  color: var(--warning-600);
}

.chapter__rate--muted {
  color: var(--text-faint);
}

.chapter__count {
  font-size: 12px;
  color: var(--text-muted);
  text-align: right;
}

@media (max-width: 640px) {
  .chapter {
    grid-template-columns: 1fr auto;
    grid-template-areas:
      'name count'
      'bar bar'
      'rate rate';
  }

  .chapter__name {
    grid-area: name;
  }

  .chapter__count {
    grid-area: count;
  }

  .chapter__bar {
    grid-area: bar;
  }

  .chapter__rate {
    grid-area: rate;
    text-align: left;
  }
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

/* D06：错题题干摘要（最多 5 条） */
.weak__stems {
  margin: var(--sp-2) 0 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12px;
  color: var(--text-faint);
}

.weak__stem {
  line-height: 1.6;
}
</style>
