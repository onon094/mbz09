<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <section class="page">
    <div class="box">
      <p class="code">404</p>
      <h1 class="title">页面不存在</h1>
      <p class="desc">地址可能已被调整，或链接输入有误。你可以返回首页继续浏览。</p>
      <div class="actions">
        <RouterLink to="/" class="btn btn--primary">返回首页</RouterLink>
        <RouterLink to="/learning" class="btn">我的课程</RouterLink>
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
  color: var(--brand-600);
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
