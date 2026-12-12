<script setup>
import { computed, nextTick, ref, watch } from 'vue'

import { formatDateTime } from '@/utils/datetime'

/**
 * 「已有未完成会话」确认弹窗（练习 / 考试共用）。
 *
 * 必须说清两件事，否则用户会在不知情的情况下丢弃作答：
 * 1. 继续作答回原会话，不扣额度；
 * 2. 重新出题会舍弃原会话，并按新的一次计数。
 */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  session: { type: Object, default: null },
  kind: { type: String, default: 'practice' },
  creating: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'continue', 'restart', 'closed'])

const panelRef = ref(null)
const confirmRef = ref(null)

const isExam = computed(() => props.kind === 'chapter_exam')
const title = computed(() => (isExam.value ? '已有考试' : '已有题目'))
const quotaHint = computed(() =>
  isExam.value
    ? '重新出题会生成新的考试，原考试将被舍弃，且会按新的一次计数（每天 1 次）。'
    : '重新出题会生成新的练习，原练习将被舍弃，且会按新的一次计数（每天 2 次）。',
)

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return
    await nextTick()
    confirmRef.value?.focus()
  },
)

function close() {
  if (props.creating) return
  emit('update:modelValue', false)
  emit('closed')
}

function onKeydown(event) {
  if (event.key === 'Escape') close()
}

function onContinue() {
  if (props.creating) return
  emit('continue')
}

function onRestart() {
  if (props.creating) return
  emit('restart')
}
</script>

<template>
  <div
    v-if="modelValue"
    class="overlay"
    role="presentation"
    @click.self="close"
  >
    <div
      ref="panelRef"
      class="dialog"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      @keydown="onKeydown"
    >
      <header class="dialog__head">
        <h2 class="dialog__title">{{ title }}</h2>
        <button type="button" class="dialog__close" aria-label="关闭" @click="close">×</button>
      </header>

      <div class="dialog__body">
        <p class="dialog__line">
          你有一份未提交的{{ isExam ? '考试' : '练习' }}：
          <strong>{{ session?.course_title || '未命名课程' }}</strong>
        </p>
        <p class="dialog__meta">
          {{ session?.question_count || 0 }} 题 · 开始于 {{ formatDateTime(session?.started_at) || '—' }}
        </p>
        <p class="dialog__desc">
          继续作答会回到这份{{ isExam ? '考试' : '练习' }}；{{ quotaHint }}
        </p>
      </div>

      <footer class="dialog__foot">
        <button type="button" class="btn" :disabled="creating" @click="onContinue">继续作答</button>
        <button
          ref="confirmRef"
          type="button"
          class="btn btn--primary"
          :disabled="creating"
          @click="onRestart"
        >
          {{ creating ? '正在出题…' : '重新出题' }}
        </button>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: grid;
  place-items: center;
  padding: var(--sp-4);
  background: rgba(27, 31, 42, 0.42);
}

.dialog {
  width: min(440px, 100%);
  background: var(--surface);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.dialog__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
}

.dialog__title {
  font-size: 15px;
  font-weight: 650;
}

.dialog__close {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-faint);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.dialog__close:hover {
  background: var(--surface-3);
  color: var(--text);
}

.dialog__body {
  padding: var(--sp-4);
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.dialog__line {
  font-size: 13px;
  color: var(--text);
}

.dialog__meta {
  font-size: 12px;
  color: var(--text-muted);
}

.dialog__desc {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
  background: var(--surface-2);
  border-radius: var(--radius-sm);
  padding: var(--sp-2) var(--sp-3);
}

.dialog__foot {
  display: flex;
  justify-content: flex-end;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
}
</style>
