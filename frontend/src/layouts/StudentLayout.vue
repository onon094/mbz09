<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppFooter from '@/components/layout/AppFooter.vue'
import AppHeader from '@/components/layout/AppHeader.vue'
import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'

const route = useRoute()
// 满屏工作台（如智能助教）不渲染站点页脚，避免整页滚动出现底部空白条。
const hideFooter = computed(() => Boolean(route.meta.hideFooter))
</script>

<template>
  <div class="shell" :class="{ 'shell--workspace': hideFooter }">
    <AppHeader />
    <main class="shell__main">
      <slot />
    </main>
    <AppFooter v-if="!hideFooter" />
    <!-- 全站智能客服悬浮窗：只在学员端出现，后台不显示 -->
    <SalesChatWidget />
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.shell__main {
  flex: 1;
  min-width: 0;
}

/* 满屏工作台：页面高度固定为视口，内容区自己负责内部滚动。 */
.shell--workspace {
  height: 100vh;
  height: 100dvh;
  min-height: 0;
}

.shell--workspace .shell__main {
  display: flex;
  flex-direction: column;
  min-height: 0;
}
</style>
