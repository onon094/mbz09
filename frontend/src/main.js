import { createApp } from 'vue'
import { createPinia } from 'pinia'

import './styles/index.css'

import App from './App.vue'
import router from './router'
import { useAppStore, useAuthStore } from './stores'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

// Element Plus 在阶段 7 管理后台按需引入，避免学习端首包加载未使用的组件库。

// 已有会话时恢复用户信息；会话失效会被清理，不阻塞首屏。
useAuthStore(pinia).restore()

// 启动后探测一次服务状态（health 是当前唯一真实接口），失败不阻断渲染。
useAppStore(pinia).checkHealth()

app.mount('#app')
