<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'

import { clearDraft, loadDraft, normalizeDraft, saveDraft } from '@/utils/practiceDraft'
import {
  answerStats,
  emptyAnswer,
  formatWarnings,
  groupQuestionSections,
  optionLetter,
  sectionIndexLabel,
} from '@/utils/practice'

import UnansweredSubmitDialog from './UnansweredSubmitDialog.vue'

/**
 * 答题卡（练习 / 考试共用）。
 *
 * 职责边界：
 * - 只管作答状态、草稿、未作答确认与分区渲染；
 * - 不调接口（提交由页面调用），便于复用与测试；
 * - 未提交会话不会拿到答案/解析，这里也不渲染它们。
 */
const props = defineProps({
  detail: { type: Object, required: true },
  rawWarnings: { type: Array, default: () => [] },
  submitting: { type: Boolean, default: false },
})

const emit = defineEmits(['submit'])

const answers = reactive({})
const restored = ref(false)
const dialogOpen = ref(false)

const questions = computed(() => props.detail?.questions || [])
const sections = computed(() => groupQuestionSections(questions.value))
const warnings = computed(() =>
  formatWarnings(props.rawWarnings, { dev: import.meta.env.DEV }),
)
const stats = computed(() => answerStats(questions.value, answers))

const practiceId = computed(() => props.detail?.practice_id || '')

function resetAnswers() {
  Object.keys(answers).forEach((key) => delete answers[key])
  questions.value.forEach((question) => {
    answers[question.question_id] = emptyAnswer(question)
  })
}

function init() {
  resetAnswers()
  restored.value = false

  const draft = loadDraft(practiceId.value)
  const normalized = normalizeDraft(draft, questions.value, emptyAnswer)
  if (!normalized) return

  Object.entries(normalized).forEach(([questionId, value]) => {
    if (questionId in answers) answers[questionId] = value
  })
  restored.value = true
}

watch(() => [practiceId.value, questions.value.length], init, { immediate: true })

// 每次修改都落草稿；文本在 nextTick 之后写，避免丢掉最后一次输入。
watch(
  answers,
  () => {
    if (!practiceId.value) return
    nextTick(() => saveDraft(practiceId.value, { ...answers }))
  },
  { deep: true },
)

function toggleOption(question, optionIndex) {
  if (props.submitting) return
  const current = Array.isArray(answers[question.question_id]) ? answers[question.question_id] : []
  const set = new Set(current)
  if (set.has(optionIndex)) set.delete(optionIndex)
  else set.add(optionIndex)
  answers[question.question_id] = [...set].sort((left, right) => left - right)
}

function isChecked(question, optionIndex) {
  const current = answers[question.question_id]
  return Array.isArray(current) && current.includes(optionIndex)
}

function codeAnswerOf(question, blankIndex) {
  const current = answers[question.question_id]
  return Array.isArray(current) ? String(current[blankIndex] ?? '') : ''
}

function setCodeAnswer(question, blankIndex, value) {
  const current = Array.isArray(answers[question.question_id])
    ? [...answers[question.question_id]]
    : Array.from({ length: Number(question.content?.blanks || 0) }, () => '')
  current[blankIndex] = value
  answers[question.question_id] = current
}

function requestSubmit() {
  if (props.submitting) return
  if (stats.value.unanswered > 0) {
    dialogOpen.value = true
    return
  }
  doSubmit()
}

function doSubmit() {
  dialogOpen.value = false
  const payload = questions.value.map((question) => {
    const answer = answers[question.question_id]
    const content = answer === undefined ? emptyAnswer(question) : answer
    return {
      question_id: question.question_id,
      answer_content:
        question.question_type === 'indefinite' && Array.isArray(content)
          ? [...new Set(content.map(Number))].sort((left, right) => left - right)
          : content,
    }
  })
  emit('submit', payload)
}

/** 提交成功后由页面调用，清掉本地草稿。 */
function clearLocalDraft() {
  clearDraft(practiceId.value)
}

defineExpose({ clearLocalDraft })
</script>

<template>
  <div class="sheet">
    <div v-if="warnings.length" class="banner banner--warn" role="status">
      <p v-for="warning in warnings" :key="warning">{{ warning }}</p>
    </div>

    <div v-if="restored" class="banner banner--ok" role="status">
      已恢复上次未提交的作答，可以继续答题。
    </div>

    <section v-for="section in sections" :key="section.type" class="section">
      <header class="section__head">
        <h2 class="section__title">
          {{ sectionIndexLabel(section.index) }}、{{ section.label }}
        </h2>
        <span class="section__count">共 {{ section.questions.length }} 题</span>
        <span class="section__hint">{{ section.hint }}</span>
      </header>

      <article
        v-for="(question, index) in section.questions"
        :key="question.question_id"
        class="question"
      >
        <p class="question__stem">
          <span class="question__no">{{ index + 1 }}.</span>
          <span class="question__text">{{ question.content.stem }}</span>
        </p>

        <!-- 不定项：原生 checkbox，支持键盘；不做成单选 -->
        <div v-if="question.question_type === 'indefinite'" class="options">
          <label
            v-for="(option, optionIndex) in question.content.options"
            :key="optionIndex"
            class="option"
            :class="{ 'is-on': isChecked(question, optionIndex) }"
          >
            <input
              type="checkbox"
              class="option__input"
              :checked="isChecked(question, optionIndex)"
              :disabled="submitting"
              @change="toggleOption(question, optionIndex)"
            />
            <span class="option__letter">{{ optionLetter(optionIndex) }}</span>
            <span class="option__text">{{ option }}</span>
          </label>
        </div>

        <!-- 代码填空：代码块保留 ___(n)___ 原样，输入框按 blanks 渲染 -->
        <template v-else-if="question.question_type === 'code'">
          <pre v-if="question.content.code" class="code"><code>{{ question.content.code }}</code></pre>
          <div class="blanks">
            <label
              v-for="blankIndex in question.content.blanks"
              :key="blankIndex"
              class="blank"
            >
              <span class="blank__label">空 {{ blankIndex }}</span>
              <input
                class="blank__input"
                type="text"
                spellcheck="false"
                autocomplete="off"
                :value="codeAnswerOf(question, blankIndex - 1)"
                :disabled="submitting"
                @input="setCodeAnswer(question, blankIndex - 1, $event.target.value)"
              />
            </label>
          </div>
          <p class="question__tip">区分大小写，前后空格会被忽略。</p>
        </template>

        <!-- 场景分析：先场景块再题干输入 -->
        <template v-else-if="question.question_type === 'scenario'">
          <div v-if="question.content.scenario" class="scenario">
            <span class="scenario__tag">场景</span>
            <p class="scenario__text">{{ question.content.scenario }}</p>
          </div>
          <textarea
            class="textarea"
            rows="6"
            placeholder="请输入你的解决方案"
            :value="answers[question.question_id]"
            :disabled="submitting"
            @input="answers[question.question_id] = $event.target.value"
          />
        </template>

        <!-- 论述 -->
        <textarea
          v-else
          class="textarea"
          rows="6"
          placeholder="请输入你的答案"
          :value="answers[question.question_id]"
          :disabled="submitting"
          @input="answers[question.question_id] = $event.target.value"
        />
      </article>
    </section>

    <footer class="foot">
      <p class="foot__stat">
        已答 {{ stats.answered }} / {{ stats.total }} 题，还有 {{ stats.unanswered }} 题未作答
      </p>
      <button type="button" class="btn btn--primary" :disabled="submitting" @click="requestSubmit">
        {{ submitting ? '提交判分中…' : '提交' }}
      </button>
    </footer>

    <UnansweredSubmitDialog
      v-model="dialogOpen"
      :unanswered-count="stats.unanswered"
      :submitting="submitting"
      @confirm="doSubmit"
    />
  </div>
</template>

<style scoped>
.sheet {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
}

.banner {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  font-size: 12px;
  line-height: 1.7;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.banner--warn {
  background: var(--warning-100);
  color: var(--warning-600);
}

.banner--ok {
  background: var(--success-100);
  color: var(--success-600);
}

.section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: var(--sp-4);
}

.section__head {
  display: flex;
  align-items: baseline;
  gap: var(--sp-2);
  padding-bottom: var(--sp-2);
  margin-bottom: var(--sp-3);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.section__title {
  font-size: 15px;
  font-weight: 650;
}

.section__count {
  font-size: 12px;
  color: var(--text-muted);
}

.section__hint {
  font-size: 11px;
  color: var(--text-faint);
  margin-left: auto;
}

.question + .question {
  margin-top: var(--sp-5);
  padding-top: var(--sp-4);
  border-top: 1px dashed var(--border);
}

.question__stem {
  display: flex;
  gap: var(--sp-2);
  font-size: 14px;
  line-height: 1.7;
}

.question__no {
  flex: 0 0 auto;
  color: var(--text-faint);
}

.question__text {
  white-space: pre-wrap;
}

.question__tip {
  margin-top: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}

.options {
  margin-top: var(--sp-3);
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.option {
  display: flex;
  align-items: flex-start;
  gap: var(--sp-2);
  padding: 10px var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  cursor: pointer;
  min-height: 40px;
}

.option:hover {
  border-color: var(--brand-500);
}

.option.is-on {
  border-color: var(--brand-600);
  background: var(--brand-50);
}

.option__input {
  margin-top: 3px;
  accent-color: var(--brand-600);
}

.option__letter {
  flex: 0 0 auto;
  font-weight: 600;
  color: var(--text-muted);
}

.option.is-on .option__letter {
  color: var(--brand-700);
}

.option__text {
  font-size: 13px;
  line-height: 1.65;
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

.blanks {
  margin-top: var(--sp-2);
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
}

.blank {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 12px;
  color: var(--text-muted);
}

.blank__input {
  width: 180px;
  height: 34px;
  padding: 0 var(--sp-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: 13px;
  color: var(--text);
}

.blank__input:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.scenario {
  margin-top: var(--sp-3);
  padding: var(--sp-3);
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
  line-height: 1.7;
  color: var(--text-muted);
  white-space: pre-wrap;
}

.textarea {
  width: 100%;
  margin-top: var(--sp-3);
  min-height: 150px;
  padding: var(--sp-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text);
  resize: vertical;
}

.textarea:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.foot {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow-md);
}

.foot__stat {
  font-size: 12px;
  color: var(--text-muted);
}

@media (max-width: 768px) {
  .blank__input {
    width: 120px;
  }

  .section__hint {
    margin-left: 0;
  }
}
</style>
