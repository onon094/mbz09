import { LAYOUT } from '@/router/layout'

import Forbidden from '@/views/Forbidden.vue'
import Home from '@/views/Home.vue'
import LandingView from '@/views/LandingView.vue'
import CourseDetailView from '@/views/learning/CourseDetailView.vue'
import MyCoursesView from '@/views/learning/MyCoursesView.vue'
import LoginView from '@/views/LoginView.vue'
import NotFound from '@/views/NotFound.vue'
import PendingView from '@/views/PendingView.vue'
import TeachingView from '@/views/TeachingView.vue'
import AdminPortalView from '@/views/AdminPortalView.vue'
import AnalyticsView from '@/views/analytics/AnalyticsView.vue'
import ExamEntryView from '@/views/practice/ExamEntryView.vue'
import PracticeHistoryView from '@/views/practice/PracticeHistoryView.vue'
import PracticeResultView from '@/views/practice/PracticeResultView.vue'
import PracticeSessionView from '@/views/practice/PracticeSessionView.vue'
import PracticeStartView from '@/views/practice/PracticeStartView.vue'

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
    // 智能助教：三栏（会话 / 问答 / 课件阅读），入口来自个人主页与导航。
    path: '/teaching',
    name: 'teaching',
    component: TeachingView,
    // 满屏工作台：页面本身不滚动，不渲染站点页脚，避免底部留白和整页滚动。
    meta: { title: '智能助教', layout: LAYOUT.STUDENT, requiresAuth: true, hideFooter: true },
  },
  {
    // 旧侧边栏入口：直接进开始练习，少一次点击（需求 4.1）。
    path: '/practice',
    name: 'practice',
    redirect: { name: 'practice-start' },
    meta: { title: '自主练习', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/practice/start',
    name: 'practice-start',
    component: PracticeStartView,
    meta: { title: '开始练习', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/practice/history',
    name: 'practice-history',
    component: PracticeHistoryView,
    // sessionType 由路由固定，页面不再让用户手动切换类型。
    meta: {
      title: '练习记录',
      layout: LAYOUT.STUDENT,
      requiresAuth: true,
      sessionType: 'practice',
    },
  },
  {
    path: '/practice/session/:practiceId',
    name: 'practice-session',
    component: PracticeSessionView,
    meta: { title: '自主练习', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/practice/result/:practiceId',
    name: 'practice-result',
    component: PracticeResultView,
    meta: { title: '练习回顾', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    // 章节考试复用同一套作答/结果组件，仅入口页与历史页分开。
    path: '/exam',
    name: 'exam-entry',
    component: ExamEntryView,
    meta: { title: '章节考试', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/exam/history',
    name: 'exam-history',
    component: PracticeHistoryView,
    meta: {
      title: '考试记录',
      layout: LAYOUT.STUDENT,
      requiresAuth: true,
      sessionType: 'chapter_exam',
    },
  },
  {
    path: '/exam/session/:practiceId',
    name: 'exam-session',
    component: PracticeSessionView,
    meta: { title: '章节考试', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/exam/result/:practiceId',
    name: 'exam-result',
    component: PracticeResultView,
    meta: { title: '考试回顾', layout: LAYOUT.STUDENT, requiresAuth: true },
  },
  {
    path: '/analytics',
    name: 'analytics',
    component: AnalyticsView,
    meta: { title: '学情分析', layout: LAYOUT.STUDENT, requiresAuth: true },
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
 * /teaching 现在是真实页面，旧「助教」书签直接进新路由，不再跳课程中心。
 */
export const legacyRedirects = [
  { path: '/sales', redirect: { name: 'landing' } },
  { path: '/paper', redirect: { name: 'practice' } },
  { path: '/grading', redirect: { name: 'practice-history' } },
  // 课程浏览与购买归老师平台，旧入口回到我的课程；带 id 的直接进课程详情
  { path: '/courses', redirect: { name: 'learning' } },
  {
    path: '/courses/:courseId',
    redirect: (to) => ({ name: 'learning-course', params: { courseId: to.params.courseId } }),
  },
]

/**
 * 管理后台：只留一个入口页。
 *
 * 新后台是独立构建的单独应用（独立端口 + 独立 token + hash 路由），
 * 原主站 SPA 里的后台页面已整体删除，这里不再承载任何后台业务页，
 * 只保留一个说明 + 跳转入口，避免旧书签 / 菜单链接 404。
 */
export const adminRoutes = [
  {
    path: '/admin',
    name: 'admin-portal',
    component: AdminPortalView,
    meta: { title: '管理后台', layout: LAYOUT.BLANK, requiresBackoffice: true },
  },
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
