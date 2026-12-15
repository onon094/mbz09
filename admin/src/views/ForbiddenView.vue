<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

// 路由守卫会把缺失的权限码放进 query.need；手工访问 /forbidden 时可能为空
const need = computed(() => {
  const value = route.query.need
  if (Array.isArray(value)) return value.join(', ')
  return value || '未知'
})

function goHome() {
  router.push({ name: 'dashboard' })
}
</script>

<template>
  <div class="page">
    <div class="card">
      <el-result icon="warning" title="无权限访问" :sub-title="`需要权限码：${need}`">
        <template #extra>
          <p class="tip">
            如刚完成部署，请先执行权限初始化（<code class="mono">scripts/seed_rbac.py</code>），
            再让管理员在「用户管理」中为你的账号分配角色。
          </p>
          <el-button type="primary" @click="goHome">返回首页</el-button>
        </template>
      </el-result>
    </div>
  </div>
</template>

<style scoped>
.tip {
  max-width: 560px;
  margin: 0 auto 16px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.8;
}
</style>
