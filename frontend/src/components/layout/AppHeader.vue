<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAuthStore, useUiStore } from '@/stores'

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

/**
 * 主导航按登录态分流（2026-12-12 裁决）：
 * - 游客：只看到公开展示页与课程（课程列表本身公开）；
 * - 已登录：个人主页 + 课程 + 助教 + 练习 + 学情，不再显示「首页」——落地页对已登录用户会直接跳个人主页。
 * 智能客服不在导航里，它是全站悬浮窗。
 */
const NAV = [
  { to: '/', label: '首页', guest: true },
  { to: '/learning', label: '课程', guest: true },
  { to: '/home', label: '个人主页', auth: true },
  { to: '/teaching', label: '智能助教', auth: true },
  { to: '/practice', label: 'AI 练习', auth: true },
  { to: '/analytics', label: '学情分析', auth: true },
]

const navItems = computed(() =>
  auth.isAuthenticated ? NAV.filter((item) => item.auth) : NAV.filter((item) => item.guest),
)

const menuOpen = ref(false)
const menuRef = ref(null)

const initials = computed(() => (auth.displayName || '游').slice(0, 1))

function isActive(to) {
  if (to === '/') return route.path === '/'
  return route.path.startsWith(to)
}

function toggleMenu() {
  menuOpen.value = !menuOpen.value
}

function closeMenu() {
  menuOpen.value = false
}

function onDocumentClick(event) {
  if (!menuRef.value?.contains(event.target)) closeMenu()
}

function logout() {
  // 后端会话清理在 store 内异步完成，本地会话立即清除，不阻塞跳转。
  auth.logout()
  closeMenu()
  ui.closeMobileNav()
  // 回到公开落地页：/home 需要登录，直接推 home 会被守卫弹回登录页。
  router.push({ name: 'landing' })
}

watch(
  () => route.fullPath,
  () => {
    closeMenu()
    ui.closeMobileNav()
  },
)

onMounted(() => document.addEventListener('click', onDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
</script>

<template>
  <header class="hdr">
    <div class="hdr__inner">
      <RouterLink to="/" class="brand" aria-label="码帮智 AI 首页">
        <span class="brand__mark" aria-hidden="true">码</span>
        <span class="brand__text">码帮智 <b>AI</b></span>
      </RouterLink>

      <nav class="nav" aria-label="主导航">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav__item"
          :class="{ 'is-active': isActive(item.to) }"
        >
          {{ item.label }}
        </RouterLink>
      </nav>

      <div class="hdr__right" ref="menuRef">
        <template v-if="auth.isAuthenticated">
          <button
            type="button"
            class="user"
            :aria-expanded="menuOpen"
            aria-haspopup="menu"
            @click.stop="toggleMenu"
          >
            <span class="user__avatar" aria-hidden="true">{{ initials }}</span>
            <span class="user__meta">
              <span class="user__name">{{ auth.displayName }}</span>
              <span class="user__role">{{ auth.roleLabel }}</span>
            </span>
          </button>

          <div v-if="menuOpen" class="menu" role="menu">
            <RouterLink to="/account" class="menu__item" role="menuitem">个人中心</RouterLink>
            <RouterLink v-if="auth.isBackoffice" to="/admin" class="menu__item" role="menuitem">
              管理后台
            </RouterLink>
            <button type="button" class="menu__item menu__item--danger" role="menuitem" @click="logout">
              退出登录
            </button>
          </div>
        </template>

        <template v-else>
          <RouterLink to="/login" class="btn btn--primary">原平台账号登录</RouterLink>
        </template>

        <button
          type="button"
          class="hamburger"
          :aria-expanded="ui.mobileNavOpen"
          aria-controls="mobile-nav"
          aria-label="打开导航"
          @click.stop="ui.toggleMobileNav()"
        >
          <span /><span /><span />
        </button>
      </div>
    </div>

    <div v-if="ui.mobileNavOpen" id="mobile-nav" class="mobile">
      <RouterLink
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="mobile__item"
        :class="{ 'is-active': isActive(item.to) }"
      >
        {{ item.label }}
      </RouterLink>
      <RouterLink v-if="auth.isAuthenticated" to="/account" class="mobile__item">个人中心</RouterLink>
      <RouterLink v-if="auth.isBackoffice" to="/admin" class="mobile__item">管理后台</RouterLink>
      <button v-if="auth.isAuthenticated" type="button" class="mobile__item mobile__item--danger" @click="logout">
        退出登录
      </button>
    </div>
  </header>
</template>

<style scoped>
.hdr {
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: saturate(180%) blur(12px);
  border-bottom: 1px solid var(--border);
}

.hdr__inner {
  height: var(--header-h);
  max-width: var(--page-max);
  margin: 0 auto;
  padding: 0 var(--page-pad);
  display: flex;
  align-items: center;
  gap: var(--sp-5);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  flex: 0 0 auto;
}

.brand__mark {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.brand__text {
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.brand__text b {
  color: var(--brand-600);
  font-weight: 700;
}

.nav {
  display: flex;
  align-items: center;
  gap: var(--sp-1);
  flex: 1;
  min-width: 0;
}

.nav__item {
  padding: 6px var(--sp-3);
  border-radius: var(--radius-sm);
  font-size: 14px;
  color: var(--text-muted);
  white-space: nowrap;
  transition:
    color 0.15s ease,
    background 0.15s ease;
}

.nav__item:hover {
  color: var(--text);
  background: var(--surface-3);
}

.nav__item.is-active {
  color: var(--brand-700);
  background: var(--brand-100);
  font-weight: 500;
}

.hdr__right {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  flex: 0 0 auto;
}

.user {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 4px var(--sp-2) 4px 4px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: transparent;
  cursor: pointer;
}

.user:hover {
  border-color: var(--border);
  background: var(--surface-2);
}

.user__avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--brand-100);
  color: var(--brand-700);
  font-size: 13px;
  font-weight: 600;
  display: grid;
  place-items: center;
}

.user__meta {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
  text-align: left;
}

.user__name {
  font-size: 13px;
  font-weight: 500;
}

.user__role {
  font-size: 11px;
  color: var(--text-faint);
}

.menu {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  min-width: 180px;
  padding: var(--sp-1);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-md);
  display: flex;
  flex-direction: column;
}

.menu__item {
  padding: 8px 10px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  color: var(--text);
}

.menu__item:hover {
  background: var(--surface-3);
}

.menu__item--danger {
  color: var(--danger-600);
}

.hamburger {
  display: none;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  width: 36px;
  height: 36px;
  padding: 0 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  cursor: pointer;
}

.hamburger span {
  display: block;
  height: 2px;
  border-radius: 1px;
  background: var(--text-muted);
}

.mobile {
  display: none;
  flex-direction: column;
  padding: var(--sp-2) var(--page-pad) var(--sp-3);
  border-top: 1px solid var(--border);
  background: var(--surface);
}

.mobile__item {
  padding: 10px var(--sp-2);
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  font-size: 14px;
  color: var(--text-muted);
  cursor: pointer;
}

.mobile__item.is-active {
  color: var(--brand-700);
  background: var(--brand-100);
  font-weight: 500;
}

.mobile__item--danger {
  color: var(--danger-600);
}

@media (max-width: 1024px) {
  .nav {
    gap: 0;
  }
  .nav__item {
    padding: 6px var(--sp-2);
    font-size: 13px;
  }
}

@media (max-width: 900px) {
  .nav {
    display: none;
  }
  .hamburger {
    display: flex;
  }
  .mobile {
    display: flex;
  }
  .hdr__inner {
    justify-content: space-between;
  }
}

@media (max-width: 480px) {
  .user__meta {
    display: none;
  }
}
</style>
