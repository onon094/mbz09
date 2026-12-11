<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <section class="page">
    <div class="card">
      <h2>{{ route.meta.title }}</h2>
      <p class="muted">
        该模块对应后端 <code>contexts/{{ route.meta.context }}</code>，
        页面组件待接入：在 <code>src/views/</code> 下新建，并在 <code>src/router/index.js</code> 中替换 component。
      </p>
    </div>
  </section>
</template>

<style scoped>
.page {
  padding: 28px;
}
.card {
  background: var(--surface);
  border: 1px dashed var(--border);
  border-radius: 12px;
  padding: 24px;
}
.card h2 {
  font-size: 15px;
  margin: 0 0 10px;
}
.muted {
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.7;
  margin: 0;
}
code {
  background: var(--surface-3);
  border-radius: 4px;
  padding: 1px 5px;
  font-size: 12px;
}
</style>
