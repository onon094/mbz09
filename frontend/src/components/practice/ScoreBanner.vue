<script setup>
import { computed } from 'vue'

import { formatDateTime } from '@/utils/datetime'
import { formatScore } from '@/utils/practice'

/**
 * 得分条：只展示，不做计算。
 * 得分率的分母处理在页面（有 manual_review 时按已判分题目算），这里只接收字符串。
 */
const props = defineProps({
  /* null 是合法值（人工复核未完成时没有总分），不能用 null 当构造函数。 */
  totalScore: { type: Number, default: null },
  fullScore: { type: Number, default: null },
  submittedAt: { type: String, default: '' },
  questionCount: { type: Number, default: 0 },
  correctCount: { type: Number, default: 0 },
  rateLabel: { type: String, default: '—' },
  ratePrefix: { type: String, default: '得分率' },
})

const scoreText = computed(() => formatScore(props.totalScore))
const fullText = computed(() => formatScore(props.fullScore))
</script>

<template>
  <header class="banner">
    <div class="banner__score">
      <span class="banner__label">得分</span>
      <span class="banner__value">{{ scoreText }}</span>
      <span class="banner__full">/ {{ fullText }}</span>
    </div>
    <div class="banner__meta">
      <p class="banner__time">{{ formatDateTime(submittedAt) || '—' }}</p>
      <p class="banner__line">
        共 {{ questionCount }} 题 · 答对 {{ correctCount }}/{{ questionCount }} ·
        {{ ratePrefix }} {{ rateLabel }}
      </p>
    </div>
  </header>
</template>

<style scoped>
.banner {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-4);
  padding: var(--sp-5);
  border-radius: var(--radius-lg);
  background: linear-gradient(120deg, var(--brand-700), var(--brand-500) 55%, var(--teal-500));
  color: #fff;
  flex-wrap: wrap;
}

.banner__score {
  display: flex;
  align-items: baseline;
  gap: var(--sp-2);
}

.banner__label {
  font-size: 13px;
  opacity: 0.85;
}

.banner__value {
  font-size: 34px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.02em;
}

.banner__full {
  font-size: 14px;
  opacity: 0.85;
}

.banner__meta {
  text-align: right;
}

.banner__time {
  font-size: 12px;
  opacity: 0.85;
}

.banner__line {
  font-size: 12px;
  opacity: 0.95;
}
</style>
