<script setup>
defineProps({
  title: { type: String, default: '暂无数据' },
  description: { type: String, default: '' },
  compact: { type: Boolean, default: false },
})
</script>

<template>
  <div class="empty" :class="{ 'empty--compact': compact }">
    <div class="empty__mark" aria-hidden="true">
      <svg viewBox="0 0 48 48" width="40" height="40" fill="none">
        <rect x="6" y="10" width="36" height="28" rx="6" stroke="currentColor" stroke-width="2.5" />
        <path d="M16 22h16M16 28h10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" />
      </svg>
    </div>
    <p class="empty__title">{{ title }}</p>
    <p v-if="description" class="empty__desc">{{ description }}</p>
    <div v-if="$slots.default" class="empty__actions">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--sp-2);
  padding: var(--sp-7) var(--sp-4);
  text-align: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.empty--compact {
  padding: var(--sp-5) var(--sp-4);
}

.empty__mark {
  color: var(--text-faint);
  margin-bottom: var(--sp-1);
}

.empty__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}

.empty__desc {
  font-size: 13px;
  color: var(--text-muted);
  max-width: 46ch;
}

.empty__actions {
  margin-top: var(--sp-2);
  display: flex;
  gap: var(--sp-2);
}
</style>
