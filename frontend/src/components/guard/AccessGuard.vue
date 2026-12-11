<script setup>
import { computed } from 'vue'

import { useAuthStore, usePermissionsStore } from '@/stores'

/**
 * 页面/按钮级权限包装。仅控制展示，不构成真实授权。
 */
const props = defineProps({
  permission: { type: [String, Array], default: null },
  roles: { type: [String, Array], default: null },
  mode: { type: String, default: 'any' }, // any | all
  fallback: { type: String, default: '无访问权限' },
})

const auth = useAuthStore()
const permissions = usePermissionsStore()

const codes = computed(() => {
  if (!props.permission) return []
  return Array.isArray(props.permission) ? props.permission : [props.permission]
})

const roleList = computed(() => {
  if (!props.roles) return []
  return Array.isArray(props.roles) ? props.roles : [props.roles]
})

const allowedByPermission = computed(() => {
  if (!codes.value.length) return true
  return props.mode === 'all' ? permissions.hasAll(codes.value) : permissions.hasAny(codes.value)
})

const allowedByRole = computed(() => {
  if (!roleList.value.length) return true
  return roleList.value.some((role) => auth.roles.includes(role))
})

const allowed = computed(() => allowedByPermission.value && allowedByRole.value)
</script>

<template>
  <slot v-if="allowed" />
  <slot v-else name="fallback">
    <span v-if="fallback" class="guard-note">{{ fallback }}</span>
  </slot>
</template>

<style scoped>
.guard-note {
  font-size: 12px;
  color: var(--text-faint);
}
</style>
