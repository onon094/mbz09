<script setup>
defineProps({
  text: { type: String, default: '加载中…' },
  rows: { type: Number, default: 3 },
})
</script>

<template>
  <div class="loading" role="status" aria-live="polite">
    <span class="visually-hidden">{{ text }}</span>
    <div class="loading__head">
      <span class="dot" />
      <span class="loading__text">{{ text }}</span>
    </div>
    <div class="loading__body" aria-hidden="true">
      <div v-for="row in rows" :key="row" class="loading__row" :style="{ width: `${100 - row * 8}%` }" />
    </div>
  </div>
</template>

<style scoped>
.loading {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  padding: var(--sp-4);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.loading__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  color: var(--text-muted);
  font-size: 13px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brand-500);
  animation: pulse 1.2s ease-in-out infinite;
}

.loading__body {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.loading__row {
  height: 10px;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--surface-3), var(--surface-2), var(--surface-3));
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

@keyframes shimmer {
  from {
    background-position: 200% 0;
  }
  to {
    background-position: -200% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dot,
  .loading__row {
    animation: none;
  }
}
</style>
