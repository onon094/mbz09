<script setup>
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { modules } from '@/router'
import { useAppStore } from '@/stores'

const route = useRoute()
const app = useAppStore()
app.checkHealth()
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">{{ app.appName }}</div>
      <nav class="menu">
        <RouterLink to="/" class="menu-item" :class="{ active: route.name === 'home' }">
          工作台
        </RouterLink>
        <RouterLink
          v-for="m in modules"
          :key="m.name"
          :to="m.path"
          class="menu-item"
          :class="{ active: route.name === m.name }"
        >
          {{ m.title }}
        </RouterLink>
      </nav>
      <div class="status">
        <span class="dot" :class="app.healthy === false ? 'bad' : app.healthy ? 'ok' : ''" />
        后端 {{ app.healthy === null ? '检测中' : app.healthy ? '正常' : '异常' }}
      </div>
    </aside>

    <main class="content">
      <header class="topbar">
        <h1>{{ route.meta.title }}</h1>
        <span v-if="route.meta.context" class="tag">{{ route.meta.context }}</span>
      </header>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  min-height: 100vh;
}
.sidebar {
  width: 220px;
  flex: 0 0 220px;
  background: var(--surface-2);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 20px 12px;
}
.brand {
  font-weight: 600;
  font-size: 15px;
  padding: 4px 10px 18px;
  letter-spacing: 0.02em;
}
.menu {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1;
}
.menu-item {
  padding: 9px 10px;
  border-radius: 8px;
  font-size: 14px;
  color: var(--text-muted);
  transition: background 0.15s, color 0.15s;
}
.menu-item:hover {
  background: var(--surface-3);
  color: var(--text);
}
.menu-item.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 500;
}
.status {
  font-size: 12px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-faint);
}
.dot.ok {
  background: var(--ok);
}
.dot.bad {
  background: var(--danger);
}
.content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.topbar {
  height: 60px;
  padding: 0 28px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--border);
}
.topbar h1 {
  font-size: 17px;
  font-weight: 600;
  margin: 0;
}
.tag {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--surface-3);
  border-radius: 999px;
  padding: 3px 8px;
}
</style>
