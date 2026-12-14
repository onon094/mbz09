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
  // 测试固定使用 Mock 数据源：用例不得访问真实后端/平台接口，避免外网依赖与随机失败。
  // VITE_API_MODE 必须显式设 mock：src/mocks/index.js 的默认值已改为 real
  // （否则「没有 .env」的开发环境会用 Mock 顶掉登录，见该文件注释）。
  define: {
    'import.meta.env.VITE_PLATFORM_MODE': JSON.stringify('mock'),
    'import.meta.env.VITE_API_MODE': JSON.stringify('mock'),
  },
  test: {
    environment: 'jsdom',
    globals: true,
    // 只收 .spec.js：tests/shared-markdown.test.js 用的是 node:test（见 npm run test:node），
    // 混进 vitest 会报 "No test suite found"。
    include: ['tests/**/*.spec.js'],
    setupFiles: ['./tests/setup.js'],
    restoreMocks: true,
  },
})
