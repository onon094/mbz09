<script setup>
import { computed } from 'vue'

import { useAuthStore } from '@/stores'

const auth = useAuthStore()

const user = computed(() => auth.user || {})
const displayName = computed(() => user.value.display_name || user.value.username || '—')
const username = computed(() => user.value.username || '')
const userId = computed(() => user.value.user_id || '—')
const roles = computed(() => user.value.roles || [])
const permissions = computed(() => auth.permissions || [])

// 权限码形如 admin:模块:动作，这里按第二段（模块）分组展示
const PERMISSION_GROUPS = {
  lead: '线索管理',
  conversation: '会话查看',
  question: '题目查看',
  document: '课件与知识库',
  practice: '练习记录',
  user: '用户与权限',
  student: '学情分析',
  config: '系统配置',
  monitor: '系统监控',
  audit: '审计日志',
  faq: 'FAQ 管理',
}

const permissionGroups = computed(() => {
  const grouped = new Map()
  for (const code of permissions.value) {
    const groupKey = String(code).split(':')[1] || '其他'
    if (!grouped.has(groupKey)) grouped.set(groupKey, [])
    grouped.get(groupKey).push(code)
  }
  return [...grouped.entries()].map(([groupKey, codes]) => ({
    key: groupKey,
    label: PERMISSION_GROUPS[groupKey] || groupKey,
    codes: [...codes].sort(),
  }))
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h2>个人中心</h2>
        <p>账号资料与权限来自登录态，页面仅做展示。</p>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">基本信息</h3>
      </div>
      <div class="profile-head">
        <el-avatar :size="64" :src="user.avatar || undefined" class="profile-avatar">
          {{ auth.initial }}
        </el-avatar>
        <div class="profile-main">
          <div class="profile-name">{{ displayName }}</div>
          <div class="muted">@{{ username || '—' }}</div>
          <div class="tag-row profile-roles">
            <el-tag v-for="role in roles" :key="role" size="small">{{ role }}</el-tag>
            <span v-if="!roles.length" class="muted small">未分配角色</span>
          </div>
        </div>
      </div>
      <div class="profile-meta">
        <div class="kv">
          <span class="label">用户 ID：</span>
          <span class="mono">{{ userId }}</span>
        </div>
        <div class="kv">
          <span class="label">权限数量：</span>
          <span>{{ permissions.length }} 项</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">我的权限</h3>
          <p class="card-subtitle">权限码由后端根据角色计算，前端仅做展示</p>
        </div>
        <span class="hint">共 {{ permissions.length }} 项</span>
      </div>
      <div v-if="!permissions.length" class="empty-state">暂无权限</div>
      <div v-else class="perm-list">
        <div v-for="group in permissionGroups" :key="group.key" class="perm-group">
          <div class="perm-title">
            {{ group.label }}
            <span class="muted small">· {{ group.key }}</span>
          </div>
          <div class="tag-row">
            <el-tag
              v-for="code in group.codes"
              :key="code"
              size="small"
              type="info"
              effect="plain"
            >
              <span class="mono">{{ code }}</span>
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">账号安全提示</h3>
      </div>
      <p class="hint security-line">
        账号与密码由老师平台统一管理，本后台不提供修改密码功能；如需修改密码，请前往老师平台操作。
      </p>
      <p class="hint security-line">
        忘记密码或账号异常时，请联系管理员：管理员可在「用户管理」中为账号重置密码。
      </p>
      <p class="hint security-line">
        账号启用 / 禁用由管理员在「用户管理」中维护，禁用后将无法登录后台。
      </p>
    </div>
  </div>
</template>

<style scoped>
.profile-head {
  display: flex;
  align-items: center;
  gap: 16px;
}

.profile-avatar {
  flex: 0 0 auto;
  color: #fff;
  font-size: 24px;
  font-weight: 600;
  background: linear-gradient(135deg, #7b7cff, #4c8dff);
}

.profile-main {
  min-width: 0;
}

.profile-name {
  color: var(--text);
  font-size: 18px;
  font-weight: 600;
}

.profile-roles {
  margin-top: 8px;
}

.profile-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 32px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px dashed var(--border);
}

.perm-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.perm-group {
  padding: 12px 14px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel-2);
}

.perm-title {
  margin-bottom: 8px;
  color: var(--text);
  font-size: 13px;
  font-weight: 600;
}

.perm-title .small {
  font-weight: 400;
}

.security-line {
  margin: 0 0 8px;
}

.security-line:last-child {
  margin-bottom: 0;
}
</style>
