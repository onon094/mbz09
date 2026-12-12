<script setup>
import { computed } from 'vue'

/**
 * 未作答提交确认。
 * 未作答按 0 分处理，这一点必须让用户在提交前看到，而不是提交后才发现。
 */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  unansweredCount: { type: Number, default: 0 },
  submitting: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'confirm', 'cancel'])

const count = computed(() => Math.max(0, props.unansweredCount))

function cancel() {
  if (props.submitting) return
  emit('update:modelValue', false)
  emit('cancel')
}

function confirm() {
  if (props.submitting) return
  emit('confirm')
}

function onKeydown(event) {
  if (event.key === 'Escape') cancel()
}
</script>

<template>
  <div v-if="modelValue" class="overlay" role="presentation" @click.self="cancel">
    <div class="dialog" role="dialog" aria-modal="true" aria-label="确认提交" @keydown="onKeydown">
      <header class="dialog__head">
        <h2 class="dialog__title">确认提交</h2>
      </header>

      <div class="dialog__body">
        <p class="dialog__line">提交后不能修改答案，请确认是否现在提交。</p>
        <p class="dialog__warn">还有 {{ count }} 题未作答，未作答按 0 分处理。</p>
      </div>

      <footer class="dialog__foot">
        <button type="button" class="btn" :disabled="submitting" @click="cancel">继续作答</button>
        <button type="button" class="btn btn--primary" :disabled="submitting" @click="confirm">
          {{ submitting ? '提交判分中…' : '确定提交' }}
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
  width: min(400px, 100%);
  background: var(--surface);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.dialog__head {
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
}

.dialog__title {
  font-size: 15px;
  font-weight: 650;
}

.dialog__body {
  padding: var(--sp-4);
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.dialog__line {
  font-size: 13px;
}

.dialog__warn {
  font-size: 12px;
  color: var(--warning-600);
  background: var(--warning-100);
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
