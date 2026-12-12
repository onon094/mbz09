<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAuthStore, usePermissionsStore, useUiStore } from '@/stores'

const auth = useAuthStore()
const permissions = usePermissionsStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

const menu = computed(() => permissions.visibleAdminMenu)

/**
 * 详情页（/admin/leads/:id、/admin/conversations/:id）不在菜单里，
 * 用最长前缀匹配回落到它的列表页，保证侧栏高亮与面包屑不空。
 */
function menuItemOf(path) {
  let matched = null
  menu.value.forEach((group) => {
    group.items.forEach((item) => {
      if (path === item.path) {
        matched = { group, item }
        return
      }
      if (!matched && path.startsWith(`${item.path}/`)) {
        const current = matched
        if (!current || item.path.length > current.item.path.length) matched = { group, item }
      }
    })
  })
  return matched
}

const activeItemPath = computed(() => menuItemOf(route.path)?.item.path || '')
const crumbGroup = computed(() => menuItemOf(route.path)?.group)
const crumbItem = computed(() => menuItemOf(route.path)?.item)

function logout() {
  auth.logout()
  router.push({ name: 'login', query: { backoffice: '1' } })
}
</script>

<template>
  <div class="admin">
    <aside class="sidebar" :class="{ 'sidebar--collapsed': ui.adminSidebarCollapsed }">
      <div class="sidebar__brand">
        <span class="mark" aria-hidden="true">码</span>
        <span v-if="!ui.adminSidebarCollapsed" class="brand-text">
          码帮智 <b>AI</b>
          <small>管理后台</small>
        </span>
      </div>

      <nav class="sidebar__nav" aria-label="后台菜单">
        <div v-for="group in menu" :key="group.key" class="group">
          <p v-if="!ui.adminSidebarCollapsed" class="group__label">{{ group.label }}</p>
          <RouterLink
            v-for="item in group.items"
            :key="item.path"
            :to="item.path"
            class="item"
            :class="{ 'is-active': activeItemPath === item.path }"
            :title="item.label"
          >
            <span class="item__dot" aria-hidden="true" />
            <span v-if="!ui.adminSidebarCollapsed" class="item__text">{{ item.label }}</span>
            <span v-if="!ui.adminSidebarCollapsed && item.phase > 7" class="item__tag">未开放</span>
          </RouterLink>
        </div>
      </nav>

      <div class="sidebar__foot">
        <RouterLink to="/" class="item item--quiet">
          <span class="item__dot" aria-hidden="true" />
          <span v-if="!ui.adminSidebarCollapsed">返回学习端</span>
        </RouterLink>
      </div>
    </aside>

    <div class="body">
      <header class="topbar">
        <button type="button" class="icon-btn" aria-label="折叠菜单" @click="ui.toggleAdminSidebar()">
          ☰
        </button>

        <nav class="crumb" aria-label="面包屑">
          <span class="crumb__group">{{ crumbGroup?.label || '后台' }}</span>
          <span class="crumb__sep" aria-hidden="true">/</span>
          <span class="crumb__current">{{ crumbItem?.label || route.meta.title }}</span>
        </nav>

        <div class="topbar__right">
          <span class="who">
            {{ auth.displayName }}
            <span class="badge badge--brand">{{ auth.roleLabel }}</span>
          </span>
          <button type="button" class="btn btn--ghost" @click="logout">退出</button>
        </div>
      </header>

      <main class="content">
        <slot />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin {
  display: flex;
  min-height: 100vh;
  background: var(--bg);
}

.sidebar {
  width: var(--admin-sidebar-w);
  flex: 0 0 var(--admin-sidebar-w);
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
  padding: var(--sp-4) var(--sp-3);
  background: var(--surface);
  border-right: 1px solid var(--border);
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  transition: width 0.18s ease;
}

.sidebar--collapsed {
  width: 72px;
  flex-basis: 72px;
}

.sidebar__brand {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 0 var(--sp-2) var(--sp-2);
}

.mark {
  width: 30px;
  height: 30px;
  flex: 0 0 30px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.brand-text {
  display: flex;
  flex-direction: column;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.2;
}

.brand-text b {
  color: var(--brand-600);
}

.brand-text small {
  font-size: 11px;
  font-weight: 400;
  color: var(--text-faint);
}

.sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
  flex: 1;
}

.group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.group__label {
  padding: 0 var(--sp-2);
  margin-bottom: var(--sp-1);
  font-size: 11px;
  letter-spacing: 0.06em;
  color: var(--text-faint);
  text-transform: uppercase;
}

.item {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 8px var(--sp-2);
  border-radius: var(--radius-sm);
  font-size: 13px;
  color: var(--text-muted);
  transition: background 0.15s ease, color 0.15s ease;
}

.item:hover {
  background: var(--surface-3);
  color: var(--text);
}

.item.is-active {
  background: var(--brand-100);
  color: var(--brand-700);
  font-weight: 500;
}

.item__dot {
  width: 5px;
  height: 5px;
  flex: 0 0 5px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.4;
}

.item__text {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.item__tag {
  font-size: 10px;
  color: var(--text-faint);
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
  padding: 0 6px;
}

.item--quiet {
  color: var(--text-faint);
}

.body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  height: var(--admin-topbar-h);
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  padding: 0 var(--sp-5);
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}

.icon-btn {
  width: 32px;
  height: 32px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  cursor: pointer;
  color: var(--text-muted);
}

.crumb {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 13px;
  color: var(--text-faint);
}

.crumb__current {
  color: var(--text);
  font-weight: 500;
}

.topbar__right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: var(--sp-3);
}

.who {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 13px;
}

.content {
  flex: 1;
  padding: var(--sp-5);
  min-width: 0;
}

@media (max-width: 900px) {
  .sidebar {
    position: fixed;
    z-index: 50;
    left: 0;
    top: 0;
    box-shadow: var(--shadow-lg);
  }
  .sidebar--collapsed {
    width: 0;
    flex-basis: 0;
    padding: 0;
    overflow: hidden;
    border: none;
  }
  .topbar {
    padding: 0 var(--sp-4);
  }
  .content {
    padding: var(--sp-4);
  }
  .crumb__group,
  .crumb__sep {
    display: none;
  }
}
</style>
