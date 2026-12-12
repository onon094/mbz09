<script setup>
import { useRoute } from 'vue-router'

const props = defineProps({
  title: { type: String, default: '' },
  phase: { type: Number, default: 0 },
  points: { type: Array, default: () => [] },
})

const route = useRoute()
</script>

<template>
  <section class="page">
    <div class="placeholder">
      <div class="placeholder__badge">
        <span class="dot" />
        {{ props.phase ? `阶段 ${props.phase} 建设中` : '建设中' }}
      </div>
      <h1 class="placeholder__title">{{ props.title || route.meta.title }}</h1>
      <p class="placeholder__desc">
        页面结构与路由已就绪，业务视图将在后续阶段交付。当前仅展示骨架、加载与空态能力。
      </p>

      <ul v-if="props.points.length" class="placeholder__list">
        <li v-for="point in props.points" :key="point">{{ point }}</li>
      </ul>

      <p class="placeholder__path">
        路由 <code>{{ route.fullPath }}</code>
      </p>
    </div>
  </section>
</template>

<style scoped>
.placeholder {
  max-width: 720px;
  padding: var(--sp-6) var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}

.placeholder__badge {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  height: 26px;
  padding: 0 var(--sp-3);
  border-radius: var(--radius-pill);
  background: var(--brand-50);
  color: var(--brand-700);
  font-size: 12px;
  font-weight: 500;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brand-500);
}

.placeholder__title {
  margin-top: var(--sp-4);
  font-size: 24px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.placeholder__desc {
  margin-top: var(--sp-2);
  color: var(--text-muted);
  font-size: 14px;
  max-width: 56ch;
}

.placeholder__list {
  margin: var(--sp-5) 0 0;
  padding-left: var(--sp-5);
  color: var(--text-muted);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: var(--sp-1);
}

.placeholder__path {
  margin-top: var(--sp-5);
  padding-top: var(--sp-4);
  border-top: 1px dashed var(--border);
  font-size: 12px;
  color: var(--text-faint);
}

code {
  background: var(--surface-3);
  border-radius: 4px;
  padding: 1px 6px;
}
</style>
