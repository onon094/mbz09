<script setup>
import { useAppStore } from '@/stores'

const app = useAppStore()
const year = new Date().getFullYear()
</script>

<template>
  <footer class="ftr">
    <div class="ftr__inner">
      <div class="ftr__brand">
        <span class="ftr__mark" aria-hidden="true">码</span>
        <span>码帮智 AI · 智能教育平台</span>
      </div>

      <nav class="ftr__links" aria-label="页脚导航">
        <RouterLink to="/learning">我的课程</RouterLink>
        <RouterLink to="/practice">AI 练习</RouterLink>
        <RouterLink to="/analytics">学情分析</RouterLink>
      </nav>

      <div class="ftr__meta">
        <span :class="['status', { 'status--ok': app.healthy, 'status--bad': app.healthError }]">
          {{ app.mode === 'mock' ? '演示数据模式' : '生产接口模式' }} · 服务{{ app.statusText }}
        </span>
        <span>© {{ year }} 码帮智</span>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.ftr {
  margin-top: var(--sp-8);
  border-top: 1px solid var(--border);
  background: var(--surface);
}

.ftr__inner {
  max-width: var(--page-max);
  margin: 0 auto;
  padding: var(--sp-5) var(--page-pad);
  display: flex;
  align-items: center;
  gap: var(--sp-5);
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--text-muted);
}

.ftr__brand {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
}

.ftr__mark {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.ftr__links {
  display: flex;
  gap: var(--sp-4);
}

.ftr__links a:hover {
  color: var(--brand-600);
}

.ftr__meta {
  margin-left: auto;
  display: flex;
  gap: var(--sp-4);
  color: var(--text-faint);
}

.status--ok {
  color: var(--success-600);
}

.status--bad {
  color: var(--danger-600);
}

@media (max-width: 768px) {
  .ftr__meta {
    margin-left: 0;
    width: 100%;
    justify-content: space-between;
  }
}
</style>
