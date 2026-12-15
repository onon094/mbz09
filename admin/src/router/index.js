import { createRouter, createWebHistory } from 'vue-router'

import Home from '@/views/Home.vue'
import PlaceholderView from '@/views/PlaceholderView.vue'

// 与后端 contexts/ 一一对应的业务模块；后续替换为真实页面组件
export const modules = [
  { path: '/sales', name: 'sales', title: '销售助手', context: 'sales_assistant' },
  { path: '/teaching', name: 'teaching', title: '教学助手', context: 'teaching_assistant' },
  { path: '/practice', name: 'practice', title: '自主练习', context: 'self_practice' },
  { path: '/paper', name: 'paper', title: '试卷生成', context: 'exam_paper_generation' },
  { path: '/grading', name: 'grading', title: '考试批改', context: 'exam_grading' },
  { path: '/analytics', name: 'analytics', title: '学情分析', context: 'learning_analytics' },
  { path: '/admin', name: 'admin', title: '管理后台', context: 'admin_console' },
]

const routes = [
  { path: '/', name: 'home', component: Home, meta: { title: '工作台' } },
  ...modules.map((m) => ({
    path: m.path,
    name: m.name,
    component: PlaceholderView,
    meta: { title: m.title, context: m.context },
  })),
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 马帮智 AI 平台` : '马帮智 AI 平台'
})

export default router
