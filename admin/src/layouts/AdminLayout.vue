<script setup>
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { filterMenuGroups, menuGroups } from '@/config/menu'
import { useAuthStore, useUiStore } from '@/stores'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const visibleGroups = computed(() => filterMenuGroups((code) => auth.hasPerm(code)))
const flatItems = computed(() => visibleGroups.value.flatMap((group) => group.items))
const activeMenu = computed(() => {
  if (route.name === 'lead-detail') return 'leads'
  if (route.name === 'conversation-detail') return 'conversations'
  return route.name
})

const openGroups = reactive({})
function syncOpenGroups() {
  menuGroups.forEach((group) => {
    if (group.items.some((item) => item.name === activeMenu.value)) {
      openGroups[group.title] = true
    }
  })
}

watch(
  () => route.fullPath,
  () => {
    ui.addTab(route)
    syncOpenGroups()
  },
  { immediate: true },
)

const breadcrumbs = computed(() => {
  const crumbs = []
  const parentName = route.meta.parent
  if (parentName) {
    const parent = router.resolve({ name: parentName })
    if (parent.meta?.title) crumbs.push({ name: parentName, title: parent.meta.title })
  }
  if (route.meta.title) crumbs.push({ title: route.meta.title })
  return crumbs
})

function go(name) {
  if (route.name !== name) router.push({ name })
}

function toggleGroup(title) {
  openGroups[title] = !openGroups[title]
}

function openTab(tab) {
  if (route.name !== tab.name || route.fullPath !== tab.path) router.push(tab.path)
}

function closeTab(tab) {
  const wasActive = route.name === tab.name
  const next = ui.removeTab(tab.name)
  if (wasActive) router.push(next?.path || '/dashboard')
}

function toggleFullscreen() {
  if (document.fullscreenElement) {
    document.exitFullscreen()
  } else {
    document.documentElement.requestFullscreen?.()
  }
}

async function handleUserCommand(command) {
  if (command === 'profile') {
    router.push({ name: 'profile' })
    return
  }
  if (command === 'logout') {
    await auth.logout()
    ui.resetTabs()
    ElMessage.success('已退出登录')
    router.replace({ name: 'login' })
  }
}
</script>

<template>
  <div class="admin-shell" :class="{ collapsed: ui.collapsed }">
    <aside class="sidebar">
      <div class="brand" @click="go('dashboard')">
        <span class="brand-mark">码</span>
        <span v-if="!ui.collapsed" class="brand-name">码帮智管理系统</span>
      </div>

      <el-scrollbar class="menu-scroll">
        <div v-if="!ui.collapsed" class="menu-content">
          <button
            class="menu-item"
            :class="{ active: activeMenu === 'dashboard' }"
            @click="go('dashboard')"
          >
            <el-icon><HomeFilled /></el-icon>
            <span>首页</span>
          </button>

          <div v-for="group in visibleGroups" :key="group.title" class="menu-group">
            <button class="group-title" @click="toggleGroup(group.title)">
              <el-icon><component :is="group.icon" /></el-icon>
              <span class="group-label">{{ group.title }}</span>
              <el-icon class="group-chevron" :class="{ open: openGroups[group.title] }">
                <ArrowDown />
              </el-icon>
            </button>
            <div v-show="openGroups[group.title]" class="group-items">
              <button
                v-for="item in group.items"
                :key="item.name"
                class="menu-item sub"
                :class="{ active: activeMenu === item.name }"
                @click="go(item.name)"
              >
                <el-icon><component :is="item.icon" /></el-icon>
                <span>{{ item.title }}</span>
              </button>
            </div>
          </div>
        </div>

        <div v-else class="collapsed-menu">
          <el-tooltip content="首页" placement="right">
            <button
              class="menu-item icon-only"
              :class="{ active: activeMenu === 'dashboard' }"
              @click="go('dashboard')"
            >
              <el-icon><HomeFilled /></el-icon>
            </button>
          </el-tooltip>
          <el-tooltip
            v-for="item in flatItems"
            :key="item.name"
            :content="item.title"
            placement="right"
          >
            <button
              class="menu-item icon-only"
              :class="{ active: activeMenu === item.name }"
              @click="go(item.name)"
            >
              <el-icon><component :is="item.icon" /></el-icon>
            </button>
          </el-tooltip>
        </div>
      </el-scrollbar>
    </aside>

    <section class="main">
      <header class="topbar">
        <button class="icon-btn" title="折叠/展开菜单" @click="ui.toggleCollapse()">
          <el-icon :size="18">
            <Fold v-if="!ui.collapsed" />
            <Expand v-else />
          </el-icon>
        </button>

        <el-breadcrumb separator="/" class="breadcrumb">
          <el-breadcrumb-item
            v-for="(crumb, index) in breadcrumbs"
            :key="`${crumb.title}-${index}`"
          >
            <a
              v-if="crumb.name"
              class="crumb-link"
              href="javascript:void(0)"
              @click="go(crumb.name)"
            >
              {{ crumb.title }}
            </a>
            <span v-else>{{ crumb.title }}</span>
          </el-breadcrumb-item>
        </el-breadcrumb>

        <div class="spacer" />

        <el-tooltip content="全屏" placement="bottom">
          <button class="icon-btn" @click="toggleFullscreen">
            <el-icon :size="17"><FullScreen /></el-icon>
          </button>
        </el-tooltip>

        <el-tooltip
          :content="ui.theme === 'dark' ? '切换到亮色' : '切换到暗色'"
          placement="bottom"
        >
          <button class="icon-btn" @click="ui.toggleTheme()">
            <el-icon :size="17">
              <Sunny v-if="ui.theme === 'dark'" />
              <Moon v-else />
            </el-icon>
          </button>
        </el-tooltip>

        <el-tooltip content="通知" placement="bottom">
          <button class="icon-btn" type="button">
            <el-icon :size="17"><Bell /></el-icon>
          </button>
        </el-tooltip>

        <el-dropdown trigger="click" @command="handleUserCommand">
          <span class="user-entry">
            <el-avatar :size="28" class="user-avatar">{{ auth.initial }}</el-avatar>
            <span class="user-name">{{ auth.displayName }}</span>
            <el-icon :size="12"><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item disabled>角色：{{ auth.rolesText }}</el-dropdown-item>
              <el-dropdown-item divided command="profile">
                <el-icon><User /></el-icon>
                个人中心
              </el-dropdown-item>
              <el-dropdown-item divided command="logout">
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </header>

      <div class="tabs-bar">
        <div
          v-for="tab in ui.tabs"
          :key="tab.name"
          class="tab"
          :class="{ active: route.name === tab.name }"
          role="button"
          tabindex="0"
          @click="openTab(tab)"
          @keydown.enter="openTab(tab)"
        >
          <el-icon v-if="tab.icon" :size="13"><component :is="tab.icon" /></el-icon>
          <span>{{ tab.title }}</span>
          <el-icon
            class="tab-close"
            :size="12"
            @click.stop="closeTab(tab)"
          >
            <Close />
          </el-icon>
        </div>
      </div>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="fade-slide" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>

      <footer class="footer">码帮智 AI 平台 · 管理后台</footer>
    </section>
  </div>
</template>

<style scoped>
.admin-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--bg);
  color: var(--text);
}

.sidebar {
  flex: 0 0 var(--sidebar-width);
  width: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--sidebar-border);
  transition: width 0.2s ease, flex-basis 0.2s ease;
}

.admin-shell.collapsed .sidebar {
  flex-basis: 64px;
  width: 64px;
}

.brand {
  height: 58px;
  flex: 0 0 58px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  cursor: pointer;
  user-select: none;
}

.brand-mark {
  width: 30px;
  height: 30px;
  flex: 0 0 30px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  background: linear-gradient(135deg, #7b7cff 0%, #4c8dff 100%);
  box-shadow: 0 4px 14px rgba(91, 108, 255, 0.35);
}

.brand-name {
  color: #f2f5fb;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.4px;
  white-space: nowrap;
}

.menu-scroll {
  flex: 1;
  min-height: 0;
}

.menu-content {
  padding: 8px 10px 18px;
}

.menu-group {
  margin-top: 6px;
}

.group-title {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 10px 6px;
  border: 0;
  background: transparent;
  color: #707d93;
  font-size: 12px;
  cursor: pointer;
  font-family: inherit;
}

.group-title:hover {
  color: #a8b4c9;
}

.group-label {
  flex: 1;
  text-align: left;
}

.group-chevron {
  transition: transform 0.18s ease;
}

.group-chevron.open {
  transform: rotate(180deg);
}

.group-items {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--sidebar-text);
  font-size: 14px;
  font-family: inherit;
  cursor: pointer;
  text-align: left;
  transition: background 0.16s ease, color 0.16s ease;
}

.menu-item:hover {
  color: #fff;
  background: var(--sidebar-hover);
}

.menu-item.active {
  color: #fff;
  background: linear-gradient(90deg, rgba(103, 108, 255, 0.95), rgba(91, 146, 255, 0.85));
  box-shadow: 0 6px 18px rgba(82, 106, 255, 0.25);
}

.menu-item.sub {
  padding-left: 28px;
}

.menu-item.icon-only {
  width: 40px;
  height: 40px;
  padding: 0;
  justify-content: center;
}

.collapsed-menu {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 10px 0;
}

.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.topbar {
  height: 56px;
  flex: 0 0 56px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}

.breadcrumb {
  flex-shrink: 1;
  min-width: 0;
}

.crumb-link {
  color: inherit;
  cursor: pointer;
}

.spacer {
  flex: 1;
}

.icon-btn {
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.icon-btn:hover {
  background: var(--hover);
  color: var(--text);
}

.user-entry {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding-left: 4px;
  color: var(--text);
  cursor: pointer;
  outline: none;
}

.user-avatar {
  background: linear-gradient(135deg, #7b7cff, #4c8dff);
  color: #fff;
  font-size: 13px;
}

.user-name {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
}

.tabs-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px 0;
  min-height: 40px;
  overflow-x: auto;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}

.tab {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  color: var(--muted);
  font-size: 12px;
  border-radius: 7px 7px 0 0;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  user-select: none;
}

.tab:hover {
  color: var(--text);
  background: var(--hover);
}

.tab.active {
  color: var(--accent);
  background: var(--tab-active);
  border-bottom-color: var(--accent);
}

.tab-close {
  border-radius: 50%;
  padding: 2px;
}

.tab-close:hover {
  background: rgba(127, 140, 170, 0.25);
}

.content {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.footer {
  flex: 0 0 38px;
  height: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
  font-size: 12px;
  background: var(--panel);
  border-top: 1px solid var(--border);
}

@media (max-width: 900px) {
  .user-name {
    display: none;
  }
}
</style>
