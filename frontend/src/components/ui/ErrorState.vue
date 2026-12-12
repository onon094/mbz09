<script setup>
import { computed } from 'vue'

const props = defineProps({
  error: { type: Object, default: null },
  title: { type: String, default: '加载失败' },
  description: { type: String, default: '' },
})

defineEmits(['retry'])

const message = computed(() => props.description || props.error?.message || '请稍后重试')
const code = computed(() => props.error?.code || '')
const requestId = computed(() => props.error?.requestId || '')
</script>

<template>
  <div class="error" role="alert">
    <div class="error__head">
      <span class="error__icon" aria-hidden="true">!</span>
      <div>
        <p class="error__title">{{ title }}</p>
        <p class="error__message">{{ message }}</p>
      </div>
    </div>
    <p v-if="code || requestId" class="error__meta">
      <span v-if="code">错误码 {{ code }}</span>
      <span v-if="requestId">请求 ID {{ requestId }}</span>
    </p>
    <div class="error__actions">
      <slot name="actions">
        <button type="button" class="btn btn--primary" @click="$emit('retry')">重试</button>
      </slot>
    </div>
  </div>
</template>

<style scoped>
.error {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  padding: var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--danger-600);
  border-radius: var(--radius);
}

.error__head {
  display: flex;
  gap: var(--sp-3);
  align-items: flex-start;
}

.error__icon {
  flex: 0 0 22px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--danger-100);
  color: var(--danger-600);
  font-weight: 700;
  font-size: 13px;
  line-height: 22px;
  text-align: center;
}

.error__title {
  font-size: 15px;
  font-weight: 600;
}

.error__message {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}

.error__meta {
  display: flex;
  gap: var(--sp-4);
  font-size: 12px;
  color: var(--text-faint);
}

.error__actions {
  display: flex;
  gap: var(--sp-2);
}
</style>
