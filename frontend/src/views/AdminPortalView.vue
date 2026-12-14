<!--
  管理后台入口（原「后台页面」已整体迁出主站 SPA）。

  新后台是独立构建的单独应用，跑在自己的端口上（见 scripts/admin_portal.py），
  好处是：与学员端完全隔离、不受主站路由与样式影响、可单独开窗口/单独部署。
  主站这里只留一个入口：说明情况 + 跳转按钮，避免旧书签和菜单链接 404。
-->
<script setup>
import { computed } from 'vue'

const portalUrl = computed(() => import.meta.env.VITE_ADMIN_PORTAL_URL || '/admin-portal/')

const detail = computed(() => {
  if (/^https?:\/\//.test(portalUrl.value)) return portalUrl.value
  return `${window.location.origin}${portalUrl.value}`
})
</script>

<template>
  <section class="portal">
    <h1 class="portal__title">管理后台已独立部署</h1>
    <p class="portal__desc">
      后台前端（学员/线索/会话/课件/题库/账号角色权限/配置与监控）已独立成单独应用，
      不再放在本页面内，避免与学员端共用路由与样式。
    </p>
    <p class="portal__hint">
      本机启动方式：<code>python scripts/admin_portal.py</code>（默认 http://127.0.0.1:5180/）
    </p>
    <a class="portal__link" :href="detail">打开管理后台（新窗口）</a>
  </section>
</template>

<style scoped>
.portal {
  max-width: 720px;
  margin: 12vh auto;
  padding: 40px 36px;
  border-radius: 16px;
  background: var(--surface, #fff);
  border: 1px solid var(--border, #e5e7eb);
  box-shadow: 0 12px 32px rgb(15 23 42 / 8%);
}

.portal__title {
  margin: 0 0 14px;
  font-size: 22px;
  font-weight: 600;
}

.portal__desc,
.portal__hint {
  margin: 0 0 12px;
  line-height: 1.8;
  color: var(--text-muted, #4b5563);
  font-size: 14px;
}

.portal__hint code {
  padding: 2px 6px;
  border-radius: 6px;
  background: var(--surface-muted, #f3f4f6);
  font-size: 13px;
}

.portal__link {
  display: inline-block;
  margin-top: 10px;
  padding: 10px 18px;
  border-radius: 10px;
  background: var(--brand, #2563eb);
  color: #fff;
  font-size: 14px;
  text-decoration: none;
}

.portal__link:hover {
  filter: brightness(1.06);
}
</style>
