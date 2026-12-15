import { createRouter, createWebHashHistory } from 'vue-router'

import AdminLayout from '@/layouts/AdminLayout.vue'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: AdminLayout,
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: { title: '首页', icon: 'HomeFilled', menu: true },
      },
      {
        path: 'leads',
        name: 'leads',
        component: () => import('@/views/LeadsView.vue'),
        meta: { title: '线索管理', icon: 'List', perm: 'admin:lead:read' },
      },
      {
        path: 'leads/:leadId',
        name: 'lead-detail',
        component: () => import('@/views/LeadDetailView.vue'),
        meta: { title: '线索详情', perm: 'admin:lead:read', parent: 'leads' },
      },
      {
        path: 'conversations',
        name: 'conversations',
        component: () => import('@/views/ConversationsView.vue'),
        meta: {
          title: '会话查看',
          icon: 'ChatDotRound',
          perm: 'admin:conversation:read',
        },
      },
      {
        path: 'conversations/:conversationId',
        name: 'conversation-detail',
        component: () => import('@/views/ConversationDetailView.vue'),
        meta: {
          title: '会话详情',
          perm: 'admin:conversation:read',
          parent: 'conversations',
        },
      },
      {
        path: 'documents',
        name: 'documents',
        component: () => import('@/views/DocumentsView.vue'),
        meta: {
          title: '课件与知识库',
          icon: 'Notebook',
          perm: 'admin:document:read',
        },
      },
      {
        path: 'analytics',
        name: 'analytics',
        component: () => import('@/views/AnalyticsView.vue'),
        meta: { title: '学情分析', icon: 'DataAnalysis', perm: 'admin:student:read' },
      },
      {
        path: 'questions',
        name: 'questions',
        component: () => import('@/views/QuestionsView.vue'),
        meta: { title: '题目查看', icon: 'Document', perm: 'admin:question:read' },
      },
      {
        path: 'users',
        name: 'users',
        component: () => import('@/views/UsersView.vue'),
        meta: { title: '用户管理', icon: 'User', perm: 'admin:user:read' },
      },
      {
        path: 'permissions',
        name: 'permissions',
        component: () => import('@/views/PermissionsView.vue'),
        meta: { title: '权限管理', icon: 'Key', perm: 'admin:user:read' },
      },
      {
        path: 'faqs',
        name: 'faqs',
        component: () => import('@/views/FaqsView.vue'),
        meta: { title: 'FAQ 管理', icon: 'Reading', perm: 'admin:faq:read' },
      },
      {
        path: 'audit',
        name: 'audit',
        component: () => import('@/views/AuditView.vue'),
        meta: { title: '审计日志', icon: 'Tickets', perm: 'admin:audit:read' },
      },
      {
        path: 'config',
        name: 'config',
        component: () => import('@/views/ConfigView.vue'),
        meta: { title: '系统配置', icon: 'Setting', perm: 'admin:config:read' },
      },
      {
        path: 'monitor',
        name: 'monitor',
        component: () => import('@/views/MonitorView.vue'),
        meta: { title: '系统监控', icon: 'Monitor', perm: 'admin:monitor:read' },
      },
      {
        path: 'profile',
        name: 'profile',
        component: () => import('@/views/ProfileView.vue'),
        meta: { title: '个人中心', icon: 'Avatar' },
      },
      {
        path: 'forbidden',
        name: 'forbidden',
        component: () => import('@/views/ForbiddenView.vue'),
        meta: { title: '无权限' },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.public) return true
  if (!auth.isLogin) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  try {
    await auth.ensureLoaded()
  } catch {
    auth.clearSession()
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.perm && !auth.hasPerm(to.meta.perm)) {
    return { name: 'forbidden', query: { need: to.meta.perm } }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 管理后台` : '管理后台 · 码帮智 AI 平台'
})

export default router
