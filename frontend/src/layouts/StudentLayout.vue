<script setup>
import AppFooter from '@/components/layout/AppFooter.vue'
import AppHeader from '@/components/layout/AppHeader.vue'
import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'
</script>

<template>
  <div class="shell">
    <AppHeader />
    <main class="shell__main">
      <slot />
    </main>
    <AppFooter />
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
</style>
