<script setup>
import { computed } from 'vue'

import {
  answerText,
  formatScore,
  keyPointsOf,
  optionLetter,
  questionStatus,
  referenceText,
} from '@/utils/practice'

/**
 * 逐题回顾卡片。
 *
 * 关键口径：
 * - manual_review 显示「待人工复核」+ 分数「—」，**不展示 0 分**；
 * - 正确/错误同时给颜色与文字（✓ 正确 / ✕ 错误），不只靠颜色；
 * - 未提交会话不会走到这里，因此这里可以放心展示参考答案与解析。
 */
const props = defineProps({
  question: { type: Object, required: true },
  index: { type: Number, default: 1 },
})

const status = computed(() => questionStatus(props.question))
const type = computed(() => props.question.question_type)

const selectedOptions = computed(() => {
  const content = props.question.answer_content
  if (!Array.isArray(content)) return []
  return content.map(Number)
})

const correctOptions = computed(() => {
  const list = props.question.reference_answer?.correct_options
  return Array.isArray(list) ? list.map(Number) : []
})

const reference = computed(() => referenceText(props.question, props.question.reference_answer))
const points = computed(() => keyPointsOf(props.question.reference_answer))
const yourAnswer = computed(() => answerText(props.question, props.question.answer_content))
const feedback = computed(() => String(props.question.feedback ?? '').trim())
const explanation = computed(() => String(props.question.explanation ?? '').trim())

const isManual = computed(() => props.question.grading_status === 'manual_review')

function optionTone(optionIndex) {
  const correct = correctOptions.value.includes(optionIndex)
  const chosen = selectedOptions.value.includes(optionIndex)
  if (correct) return 'is-correct'
  if (chosen) return 'is-wrong'
  return ''
}

function optionFlag(optionIndex) {
  const correct = correctOptions.value.includes(optionIndex)
  const chosen = selectedOptions.value.includes(optionIndex)
  if (correct) return '✓ 正确'
  if (chosen) return '✕ 已选'
  return ''
}
</script>

<template>
  <article class="review">
    <header class="review__head">
      <span class="review__no">{{ index }}</span>
      <span class="review__type">{{ type === 'indefinite' ? '不定项选择' : type === 'essay' ? '论述题' : type === 'code' ? '代码填空' : type === 'scenario' ? '场景分析' : type }}</span>
      <span class="review__score">
        {{ formatScore(question.score) }} / {{ formatScore(question.full_score) }}
      </span>
      <span class="review__status" :class="`tone-${status.tone}`">{{ status.label }}</span>
    </header>

    <div v-if="question.content.scenario" class="scenario">
      <span class="scenario__tag">场景</span>
      <p class="scenario__text">{{ question.content.scenario }}</p>
    </div>

    <p class="review__stem">{{ question.content.stem }}</p>

    <!-- 不定项 -->
    <template v-if="type === 'indefinite'">
      <ul class="options">
        <li
          v-for="(option, optionIndex) in question.content.options"
          :key="optionIndex"
          class="option"
          :class="optionTone(optionIndex)"
        >
          <span class="option__letter">{{ optionLetter(optionIndex) }}</span>
          <span class="option__text">{{ option }}</span>
          <span v-if="optionFlag(optionIndex)" class="option__flag">{{ optionFlag(optionIndex) }}</span>
        </li>
      </ul>
    </template>

    <!-- 代码 -->
    <template v-else-if="type === 'code'">
      <pre v-if="question.content.code" class="code"><code>{{ question.content.code }}</code></pre>
    </template>

    <!-- 主观题：你的作答 / AI 点评 -->
    <template v-else>
      <div class="answer">
        <p class="answer__label">你的作答</p>
        <p class="answer__text" :class="{ 'is-empty': yourAnswer === '未作答' }">{{ yourAnswer }}</p>
      </div>

      <div v-if="feedback" class="block">
        <p class="block__label">AI 点评</p>
        <p class="block__text">{{ feedback }}</p>
      </div>
      <div v-else-if="isManual" class="block">
        <p class="block__label">AI 点评</p>
        <p class="block__text">模型批改暂不可用，本题已转人工复核。</p>
      </div>
    </template>

    <dl class="meta">
      <div v-if="type !== 'essay' && type !== 'scenario'" class="meta__row">
        <dt>你的答案</dt>
        <dd :class="{ 'is-empty': yourAnswer === '未作答' }">{{ yourAnswer }}</dd>
      </div>
      <div class="meta__row">
        <dt>正确答案</dt>
        <dd>{{ reference }}</dd>
      </div>
      <div v-if="points.length" class="meta__row">
        <dt>评分要点</dt>
        <dd>
          <ul class="points">
            <li v-for="point in points" :key="point">{{ point }}</li>
          </ul>
        </dd>
      </div>
      <div v-if="feedback && (type === 'indefinite' || type === 'code')" class="meta__row">
        <dt>批改反馈</dt>
        <dd>{{ feedback }}</dd>
      </div>
      <div v-if="explanation" class="meta__row">
        <dt>解析</dt>
        <dd>{{ explanation }}</dd>
      </div>
    </dl>
  </article>
</template>

<style scoped>
.review {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.review__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding-bottom: var(--sp-2);
  margin-bottom: var(--sp-3);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.review__no {
  width: 24px;
  height: 24px;
  border-radius: 8px;
  background: var(--surface-3);
  color: var(--text-muted);
  font-size: 12px;
  font-weight: 600;
  display: grid;
  place-items: center;
}

.review__type {
  font-size: 12px;
  color: var(--text-muted);
}

.review__score {
  margin-left: auto;
  font-size: 13px;
  font-weight: 600;
}

.review__status {
  font-size: 12px;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
}

.tone-ok {
  background: var(--success-100);
  color: var(--success-600);
}

.tone-bad {
  background: var(--danger-100);
  color: var(--danger-600);
}

.tone-warn {
  background: var(--warning-100);
  color: var(--warning-600);
}

.tone-mute {
  background: var(--surface-3);
  color: var(--text-muted);
}

.review__stem {
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.scenario {
  margin-bottom: var(--sp-3);
  padding: var(--sp-2) var(--sp-3);
  border-left: 3px solid var(--brand-500);
  background: var(--brand-50);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
}

.scenario__tag {
  font-size: 11px;
  font-weight: 600;
  color: var(--brand-700);
}

.scenario__text {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.7;
  white-space: pre-wrap;
}

.options {
  list-style: none;
  margin: var(--sp-3) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.option {
  display: flex;
  align-items: flex-start;
  gap: var(--sp-2);
  padding: 8px var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 13px;
  line-height: 1.65;
}

.option.is-correct {
  border-color: var(--success-600);
  background: var(--success-100);
}

.option.is-wrong {
  border-color: var(--danger-600);
  background: var(--danger-100);
}

.option__letter {
  font-weight: 600;
  color: var(--text-muted);
}

.option__flag {
  margin-left: auto;
  font-size: 12px;
  white-space: nowrap;
}

.code {
  margin: var(--sp-3) 0 0;
  padding: var(--sp-3);
  border-radius: var(--radius-sm);
  background: #1e2230;
  color: #e6e9f2;
  font-size: 12.5px;
  line-height: 1.7;
  overflow-x: auto;
  white-space: pre;
}

.answer {
  margin-top: var(--sp-3);
  padding: var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.answer__label {
  font-size: 11px;
  color: var(--text-faint);
}

.answer__text {
  margin-top: 2px;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.answer__text.is-empty,
.meta dd.is-empty {
  color: var(--text-faint);
}

.block {
  margin-top: var(--sp-2);
  padding: var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.block__label {
  font-size: 11px;
  color: var(--text-faint);
}

.block__text {
  margin-top: 2px;
  font-size: 13px;
  line-height: 1.7;
}

.meta {
  margin: var(--sp-3) 0 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.meta__row {
  display: flex;
  gap: var(--sp-2);
  font-size: 12.5px;
}

.meta dt {
  flex: 0 0 64px;
  color: var(--text-faint);
}

.meta dd {
  margin: 0;
  flex: 1;
  min-width: 0;
  line-height: 1.7;
  word-break: break-word;
}

.points {
  margin: 0;
  padding-left: var(--sp-4);
}
</style>
