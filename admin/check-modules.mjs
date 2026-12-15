// 启动自检：用 Vite SSR 加载入口模块，捕获模块级异常（如 TDZ、循环引用）。
// 用法：node check-modules.mjs
//
// 说明：/src/router/index.js 依赖浏览器的 location/history，
// 在 Node 里无法求值，因此不列入本检查（它由 vite build 与浏览器验证覆盖）。
import { createServer } from 'vite'

const MODULES = [
  '/src/api/request.js',
  '/src/api/admin.js',
  '/src/stores/auth.js',
  '/src/stores/ui.js',
  '/src/layouts/AdminLayout.vue',
  '/src/views/Login.vue',
  '/src/views/Dashboard.vue',
  '/src/views/Profile.vue',
  '/src/views/Forbidden.vue',
  '/src/views/leads/List.vue',
  '/src/views/leads/Detail.vue',
  '/src/views/conversations/List.vue',
  '/src/views/conversations/Detail.vue',
  '/src/views/documents/List.vue',
  '/src/views/questions/List.vue',
  '/src/views/users/List.vue',
  '/src/views/permissions/Index.vue',
  '/src/views/system/Config.vue',
  '/src/views/system/Monitor.vue',
  '/src/views/analytics/Detail.vue',
]

const server = await createServer({
  configFile: './vite.config.js',
  server: { middlewareMode: true },
  appType: 'custom',
  logLevel: 'error',
})

let failed = 0
for (const m of MODULES) {
  try {
    await server.ssrLoadModule(m)
    console.log('OK   ', m)
  } catch (err) {
    failed += 1
    console.log('FAIL ', m)
    console.log('      ', String(err?.message || err).split('\n')[0])
  }
}

await server.close()
console.log(failed === 0 ? '\n全部通过' : `\n有 ${failed} 个模块加载失败`)
process.exit(failed === 0 ? 0 : 1)
