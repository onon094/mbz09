import { defineAsyncComponent, createApp } from 'vue'
import { createPinia } from 'pinia'

import './styles/index.css'

import App from './App.vue'
import router from './router'
import { useAppStore, useAuthStore } from './stores'

const app = createApp(App)
const pinia = createPinia()

// 公共侧提供的 Markdown 组件（HTML 通道）；助教/课件走各自的 token 通道组件。
// 异步注册：markdown-it + highlight.js 约 380KB，不能进首屏主包。
app.component(
  'SharedMarkdown',
  defineAsyncComponent(() => import('./components/SharedMarkdown.vue')),
)
app.use(pinia)
app.use(router)

// 已有会话时恢复用户信息；会话失效会被清理，不阻塞首屏。
useAuthStore(pinia).restore()

// 启动后探测一次服务状态（health 是当前唯一真实接口），失败不阻断渲染。
useAppStore(pinia).checkHealth()

app.mount('#app')
