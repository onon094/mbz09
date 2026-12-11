import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  // 测试固定使用 Mock 数据源：用例不得访问真实老师平台接口，避免外网依赖与随机失败。
  define: {
    'import.meta.env.VITE_PLATFORM_MODE': JSON.stringify('mock'),
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['tests/**/*.spec.js'],
    setupFiles: ['./tests/setup.js'],
    restoreMocks: true,
  },
})
