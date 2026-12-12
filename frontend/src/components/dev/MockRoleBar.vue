<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import { ROLE, ROLE_LABELS } from '@/config/roles'
import { useAuthStore } from '@/stores'

/**
 * 仅 mock 模式可见的演示身份切换器。
 * 不设置任何独立状态，直接走 store 的 mock 会话（token 带 mock. 前缀），
 * 真实模式下组件不渲染，也不会写入任何 token。
 */
const auth = useAuthStore()
const router = useRouter()
const open = ref(false)

const roles = [ROLE.STUDENT, ROLE.TEACHER, ROLE.SALES, ROLE.ADMIN]
const visible = computed(() => auth.isMockMode)
const currentRole = computed(() => (auth.isMockSession ? auth.roles[0] : null))

function pick(role) {
  if (!role) {
    auth.logout()
    // 取消演示身份后回公开落地页：个人主页需要登录。
    router.push({ name: 'landing' })
    return
  }
  auth.applyMockLogin(role)
  router.push(role === ROLE.STUDENT ? { name: 'home' } : { name: 'admin-dashboard' })
}
</script>

<template>
  <div v-if="visible" class="devbar">
    <button v-if="!open" type="button" class="devbar__toggle" @click="open = true">
      演示身份
    </button>

    <div v-else class="devbar__panel">
      <div class="devbar__head">
        <span class="devbar__label">演示模式 · 身份</span>
        <button type="button" class="devbar__close" aria-label="收起" @click="open = false">×</button>
      </div>
      <div class="devbar__roles">
        <button
          v-for="role in roles"
          :key="role"
          type="button"
          class="role"
          :class="{ 'is-active': currentRole === role }"
          @click="pick(role)"
        >
          {{ ROLE_LABELS[role] }}
        </button>
        <button type="button" class="role" :class="{ 'is-active': !currentRole }" @click="pick(null)">
          游客
        </button>
      </div>
      <p class="devbar__hint">仅演示权限展示，不代表真实授权。</p>
    </div>
  </div>
</template>

<style scoped>
.devbar {
  position: fixed;
  left: var(--sp-4);
  bottom: var(--sp-4);
  z-index: 90;
}

.devbar__toggle {
  height: 30px;
  padding: 0 var(--sp-3);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--text-muted);
  font-size: 12px;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
}

.devbar__panel {
  width: 248px;
  padding: var(--sp-3);
  background: var(--surface);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius);
  box-shadow: var(--shadow-md);
}

.devbar__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--sp-2);
}

.devbar__label {
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--text-faint);
  text-transform: uppercase;
}

.devbar__close {
  border: none;
  background: transparent;
  font-size: 16px;
  line-height: 1;
  color: var(--text-faint);
  cursor: pointer;
}

.devbar__roles {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: var(--sp-1);
}

.role {
  height: 30px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
}

.role:hover {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.role.is-active {
  border-color: var(--brand-600);
  background: var(--brand-100);
  color: var(--brand-700);
  font-weight: 500;
}

.devbar__hint {
  margin-top: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}
</style>
