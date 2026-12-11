<script setup>
import { useRoute } from 'vue-router'
import { useAppStore } from '@/stores'

const route = useRoute()
const app = useAppStore()
</script>

<template>
  <section class="page">
    <div class="card">
      <h2>平台概览</h2>
      <p class="muted">
        后端状态：{{ app.healthy === null ? '检测中…' : app.healthy ? '正常' : '不可达' }}
        <span v-if="app.version">· {{ app.version }} ({{ app.env }})</span>
      </p>
    </div>

    <div class="grid">
      <RouterLink to="/teaching" class="card link">
        <h3>教学助手</h3>
        <p class="muted">备课、讲解、答疑</p>
      </RouterLink>
      <RouterLink to="/practice" class="card link">
        <h3>自主练习</h3>
        <p class="muted">自适应推荐与错题重练</p>
      </RouterLink>
      <RouterLink to="/paper" class="card link">
        <h3>试卷生成</h3>
        <p class="muted">按蓝图自动组卷</p>
      </RouterLink>
      <RouterLink to="/analytics" class="card link">
        <h3>学情分析</h3>
        <p class="muted">掌握度画像与薄弱点诊断</p>
      </RouterLink>
    </div>

    <p class="muted small">当前路由：{{ route.fullPath }}</p>
  </section>
</template>

<style scoped>
.page {
  padding: 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px 20px;
}
.card h2 {
  font-size: 15px;
  margin: 0 0 8px;
}
.card h3 {
  font-size: 14px;
  margin: 0 0 6px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 14px;
}
.link {
  transition: border-color 0.15s, transform 0.15s;
}
.link:hover {
  border-color: var(--accent);
  transform: translateY(-2px);
}
.muted {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0;
}
.small {
  font-size: 12px;
}
</style>
