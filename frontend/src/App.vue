<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { RouterView, useRoute } from 'vue-router'

import MockRoleBar from '@/components/dev/MockRoleBar.vue'
import LearningLayout from '@/layouts/LearningLayout.vue'
import StudentLayout from '@/layouts/StudentLayout.vue'
import { LAYOUT, resolveLayout } from '@/router/layout'
import { useAuthStore } from '@/stores'

// 后台布局已随后台前端整体迁出（现在是独立应用），主站只剩学员/学习两种布局。
const LAYOUT_COMPONENTS = {
  [LAYOUT.STUDENT]: StudentLayout,
  [LAYOUT.LEARNING]: LearningLayout,
}

const route = useRoute()
const auth = useAuthStore()

const layoutName = computed(() => resolveLayout(route))
const layoutComponent = computed(() => LAYOUT_COMPONENTS[layoutName.value] || null)

function onUnauthorized() {
  auth.handleUnauthorized()
}

onMounted(() => window.addEventListener('mbz:unauthorized', onUnauthorized))
onBeforeUnmount(() => window.removeEventListener('mbz:unauthorized', onUnauthorized))
</script>

<template>
  <component :is="layoutComponent" v-if="layoutComponent">
    <RouterView />
  </component>
  <div v-else class="blank-shell">
    <RouterView />
  </div>

  <MockRoleBar />
</template>

<style scoped>
.blank-shell {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: var(--sp-5);
  background:
    radial-gradient(900px 380px at 50% -20%, var(--brand-100), transparent 60%),
    var(--bg);
}
</style>
