<script setup>
import { RouterLink, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores'

const auth = useAuthStore()
const router = useRouter()

function switchAccount() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <section class="page">
    <div class="box">
      <p class="code">403</p>
      <h1 class="title">权限不足</h1>
      <p class="desc">
        当前账号（{{ auth.displayName }}）没有访问该页面的权限。前端提示仅供体验，真实权限由后端校验。
      </p>
      <div class="actions">
        <RouterLink to="/" class="btn btn--primary">返回首页</RouterLink>
        <button type="button" class="btn" @click="switchAccount">切换账号</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.box {
  max-width: 560px;
  margin: var(--sp-7) auto;
  padding: var(--sp-7) var(--sp-5);
  text-align: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
}

.code {
  font-size: 48px;
  font-weight: 700;
  line-height: 1;
  color: var(--warning-600);
  letter-spacing: -0.03em;
}

.title {
  margin-top: var(--sp-3);
  font-size: 20px;
  font-weight: 650;
}

.desc {
  margin-top: var(--sp-2);
  color: var(--text-muted);
  font-size: 14px;
}

.actions {
  margin-top: var(--sp-5);
  display: flex;
  gap: var(--sp-2);
  justify-content: center;
  flex-wrap: wrap;
}
</style>
