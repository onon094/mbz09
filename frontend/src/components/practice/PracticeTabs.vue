<script setup>
import { RouterLink, useRoute } from 'vue-router'

/**
 * 练习/考试二级导航：开始练习 / 练习记录 / 章节考试 / 考试记录。
 * 答题页与结果页不显示（避免误点离开），由页面决定是否挂载。
 */
const route = useRoute()

const TABS = [
  { to: '/practice/start', label: '开始练习', match: ['practice-start'] },
  { to: '/practice/history', label: '练习记录', match: ['practice-history'] },
  { to: '/exam', label: '章节考试', match: ['exam-entry'] },
  { to: '/exam/history', label: '考试记录', match: ['exam-history'] },
]

function isActive(tab) {
  return tab.match.includes(String(route.name || ''))
}
</script>

<template>
  <nav class="tabs" aria-label="练习与考试导航">
    <RouterLink
      v-for="tab in TABS"
      :key="tab.to"
      :to="tab.to"
      class="tab"
      :class="{ 'is-active': isActive(tab) }"
      :aria-current="isActive(tab) ? 'page' : undefined"
    >
      {{ tab.label }}
    </RouterLink>
  </nav>
</template>

<style scoped>
.tabs {
  display: flex;
  gap: var(--sp-1);
  padding: 4px;
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
  background: var(--surface);
  width: fit-content;
  max-width: 100%;
  overflow-x: auto;
}

.tab {
  padding: 6px 14px;
  border-radius: var(--radius-pill);
  font-size: 13px;
  color: var(--text-muted);
  white-space: nowrap;
}

.tab:hover {
  color: var(--brand-600);
}

.tab.is-active {
  background: var(--brand-600);
  color: #fff;
  font-weight: 550;
}
</style>
