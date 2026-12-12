import { PERMISSION } from '@/config/roles'
import { LAYOUT } from '@/router/layout'

import Forbidden from '@/views/Forbidden.vue'
import Home from '@/views/Home.vue'
import LandingView from '@/views/LandingView.vue'
import CourseDetailView from '@/views/learning/CourseDetailView.vue'
import MyCoursesView from '@/views/learning/MyCoursesView.vue'
import LoginView from '@/views/LoginView.vue'
import NotFound from '@/views/NotFound.vue'
import PendingView from '@/views/PendingView.vue'

/**
 * 前端路由按用户使用场景划分，与后端 Context / API 路径解耦。
 *
 * 范围约定（2026-12-12 组长裁决）：
 * - 不做本地注册、账号绑定：账号统一来自老师平台授权，登录只有一个入口；
 * - 不做课程管理：课程、章节、视频、进度留在原平台，这里只读课程基础数据与资料；
 * - 智能客服不占页面入口，以全站悬浮窗形式出现在「登录前的展示页」与「登录后的个人主页」；
 * - 助教、练习、学情等其余入口放在登录后的个人主页 `/home`。
 */
const pending = (title, phase, extra = {}) => ({
  component: PendingView,
  meta: { title, phase, layout: LAYOUT.STUDENT, ...extra },
})

export const studentRoutes = [
  {
    // 公开落地页：未登录可见，只展示客服价值、平台课程与账号说明。
    path: '/',
    name: 'landing',
    component: LandingView,
    meta: { title: '智能客服', layout: LAYOUT.STUDENT },
  },
  {
    // 登录后的个人主页：助教、练习、学情入口与课程展示。
    path: '/home',
    name: 'home',
    component: Home,
    meta: { title: '个人主页', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { title: '账号登录', layout: LAYOUT.BLANK, guestOnly: true },
  },
  {
    path: '/account',
    name: 'account',
    ...pending('个人中心', 3, { requiresAuth: true }),
  },
  {
    path: '/learning',
    name: 'learning',
    component: MyCoursesView,
    // 课程目录在老师平台上是公开数据（列表接口不要求凭证），
    // 因此这里不强制登录；个性化数据（进度、练习、学情）才需要登录。
    meta: { title: '课程中心', layout: LAYOUT.STUDENT },
  },
  {
    path: '/learning/:courseId',
    name: 'learning-course',
    component: CourseDetailView,
    meta: { title: '课程详情', layout: LAYOUT.STUDENT },
  },
  {
    path: '/practice',
    name: 'practice',
    ...pending('自主练习', 5, { requiresAuth: true }),
  },
  {
    path: '/practice/history',
    name: 'practice-history',
    ...pending('练习历史', 5, { requiresAuth: true }),
  },
  {
    path: '/exam',
    name: 'exam',
    ...pending('章节考试', 5, { requiresAuth: true }),
  },
  {
    path: '/exam/history',
    name: 'exam-history',
    ...pending('考试历史', 5, { requiresAuth: true }),
  },
  {
    path: '/practice/:practiceId/answer',
    name: 'practice-answer',
    ...pending('作答', 5, { requiresAuth: true }),
  },
  {
    path: '/practice/:practiceId/result',
    name: 'practice-result',
    ...pending('成绩与反馈', 5, { requiresAuth: true }),
  },
  {
    path: '/analytics',
    name: 'analytics',
    ...pending('学情分析', 6, { requiresAuth: true }),
  },
]

/** 视频学习使用独立三栏布局（左目录 / 中播放 / 右助教）。 */
export const learningRoutes = [
  {
    path: '/learning/:courseId/:videoId',
    name: 'video-learning',
    component: PendingView,
    meta: {
      title: '视频学习',
      phase: 4,
      layout: LAYOUT.LEARNING,
      requiresAuth: true,
    },
  },
]

/**
 * 旧路径仅做重定向，保留外部链接与书签可用。
 * /sales 已整合为全站客服悬浮窗，未登录回公开展示页，登录后回个人主页（由守卫决定）。
 */
export const legacyRedirects = [
  { path: '/sales', redirect: { name: 'landing' } },
  { path: '/teaching', redirect: { name: 'learning' } },
  { path: '/paper', redirect: { name: 'practice' } },
  { path: '/grading', redirect: { name: 'practice-history' } },
  // 课程浏览与购买归老师平台，旧入口回到我的课程；带 id 的直接进课程详情
  { path: '/courses', redirect: { name: 'learning' } },
  {
    path: '/courses/:courseId',
    redirect: (to) => ({ name: 'learning-course', params: { courseId: to.params.courseId } }),
  },
]

const adminPage = (path, name, title, phase, permissions = []) => ({
  path,
  name,
  component: PendingView,
  meta: {
    title,
    phase,
    layout: LAYOUT.ADMIN,
    requiresBackoffice: true,
    permissions,
  },
})

/**
 * 管理后台只保留 AI 业务管理。
 * 账号与角色由老师平台授权，因此没有用户管理、角色权限页面。
 */
export const adminRoutes = [
  { path: '/admin', name: 'admin', redirect: { name: 'admin-dashboard' } },
  adminPage('/admin/dashboard', 'admin-dashboard', '数据概览', 7),
  adminPage('/admin/conversations', 'admin-conversations', '会话记录', 7, [
    PERMISSION.CONVERSATION_SALES_READ,
    PERMISSION.CONVERSATION_TEACHING_READ,
  ]),
  adminPage('/admin/leads', 'admin-leads', '客户线索', 7, [PERMISSION.LEAD_READ]),
  adminPage('/admin/courses', 'admin-courses', '课程（只读）', 7, [PERMISSION.COURSE_READ]),
  adminPage('/admin/questions', 'admin-questions', '题目管理', 7, [PERMISSION.QUESTION_READ]),
  adminPage('/admin/knowledge', 'admin-knowledge', '知识库', 9, [PERMISSION.KNOWLEDGE_READ]),
  adminPage('/admin/faq', 'admin-faq', 'FAQ', 9, [PERMISSION.KNOWLEDGE_READ]),
  adminPage('/admin/analytics', 'admin-analytics', '运营分析', 9, [PERMISSION.ANALYTICS_READ]),
  adminPage('/admin/settings', 'admin-settings', '系统设置', 9, [PERMISSION.SYSTEM_READ]),
  adminPage('/admin/monitor', 'admin-monitor', '运行监控', 9, [PERMISSION.SYSTEM_READ]),
]

export const fallbackRoutes = [
  {
    path: '/403',
    name: 'forbidden',
    component: Forbidden,
    meta: { title: '权限不足', layout: LAYOUT.STUDENT },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: NotFound,
    meta: { title: '页面不存在', layout: LAYOUT.STUDENT },
  },
]

export const routes = [
  ...studentRoutes,
  ...learningRoutes,
  ...legacyRedirects,
  ...adminRoutes,
  ...fallbackRoutes,
]
