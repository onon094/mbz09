import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

/**
 * 课程封面代理。
 *
 * 老师平台的封面图在阿里云 OSS 上，bucket 开了 Referer 防盗链，白名单只有
 * `https://www.mbz-edu.cn/`。浏览器从 localhost 直连一律 403，且前端无法伪造 Referer，
 * 只能由服务器转发时替它补上。详见 src/utils/cover.js 与 docs/cover-proxy.md。
 *
 * 部署到 nginx 时需要等价配置（同源 /cover-proxy/ 前缀）。
 */
const coverProxy = {
  '/cover-proxy': {
    target: process.env.VITE_COVER_OSS_ORIGIN || 'https://gjblog.oss-cn-shenzhen.aliyuncs.com',
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/cover-proxy/, ''),
    // 关键：替浏览器补上平台白名单内的 Referer，否则 OSS 返回 403。
    headers: {
      Referer: process.env.VITE_COVER_REFERER || 'https://www.mbz-edu.cn/',
    },
  },
}

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // 本地开发直接转发到 FastAPI，避免跨域配置
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://localhost:8000',
        changeOrigin: true,
      },
      ...coverProxy,
    },
  },
  // 预览构建产物时同样需要封面代理，否则 `vite preview` 下又会全是占位图。
  preview: {
    port: 4173,
    proxy: coverProxy,
  },
})
