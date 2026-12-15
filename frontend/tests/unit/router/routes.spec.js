import { describe, expect, it } from 'vitest'

import { LAYOUT, resolveLayout } from '@/router/layout'
import { adminRoutes, legacyRedirects, routes, studentRoutes } from '@/router/routes'

describe('路由表（按使用场景划分）', () => {
  it('路由 name 唯一', () => {
    const names = routes.map((route) => route.name).filter(Boolean)
    expect(new Set(names).size).toBe(names.length)
  })

  it('所有带组件的页面都有标题，供文档标题与面包屑使用', () => {
    routes
      .filter((route) => route.component)
      .forEach((route) => {
        expect(route.meta?.title, `${route.path} 缺少 meta.title`).toBeTruthy()
      })
  })

  it('404 兜底存在且命名为 not-found', () => {
    const fallback = routes.find((route) => route.path === '/:pathMatch(.*)*')
    expect(fallback?.name).toBe('not-found')
  })

  it('403 页面存在', () => {
    expect(routes.some((route) => route.path === '/403')).toBe(true)
  })

  it('旧路径与已裁剪入口重定向到保留页面', () => {
    const map = Object.fromEntries(legacyRedirects.map((item) => [item.path, item.redirect.name]))
    expect(map).toEqual({
      // 客服已整合为全站悬浮窗：未登录回公开展示页，登录后由守卫送到个人主页
      '/sales': 'landing',
      '/paper': 'practice',
      '/grading': 'practice-history',
      '/courses': 'learning',
      // 带课程 id 的旧链接直接进课程详情，保留参数
      '/courses/:courseId': 'redirect',
    })
  })

  it('旧课程详情链接重定向后保留 courseId', () => {
    const route = legacyRedirects.find((item) => item.path === '/courses/:courseId')
    const resolved = route.redirect({ params: { courseId: 'c-1' } })
    expect(resolved).toEqual({ name: 'learning-course', params: { courseId: 'c-1' } })
  })

  it('我的课程与课程详情是真实页面，不是占位', () => {
    const byName = Object.fromEntries(routes.filter((r) => r.name).map((r) => [r.name, r]))

    // 占位页统一带 phase 标记；真实页面没有
    expect(byName.learning.meta.phase).toBeUndefined()
    expect(byName['learning-course'].meta.phase).toBeUndefined()
    expect(byName['video-learning'].meta.phase).toBe(4)

    // 三者是不同的组件实例，不是同一个 PendingView
    expect(byName.learning.component).not.toBe(byName['video-learning'].component)
    expect(byName['learning-course'].component).not.toBe(byName['video-learning'].component)
    expect(byName.learning.component).not.toBe(byName['learning-course'].component)
  })

  it('课程目录不强制登录（平台课程列表本身公开），但禁止后台身份', () => {
    const list = routes.find((route) => route.name === 'learning')
    const detail = routes.find((route) => route.name === 'learning-course')

    expect(list.meta.requiresAuth).toBeFalsy()
    expect(detail.meta.requiresAuth).toBeFalsy()
    expect(detail.meta.requiresBackoffice).toBeUndefined()
    expect(detail.meta.layout).toBe(LAYOUT.STUDENT)
  })

  it('不再按后端 Context 生成独立页面', () => {
    const componentPaths = routes.filter((route) => route.component).map((route) => route.path)
    expect(componentPaths).not.toContain('/paper')
    expect(componentPaths).not.toContain('/grading')
    expect(componentPaths).not.toContain('/sales')
  })

  it('助教 / 练习 / 考试 / 学情已是真实页面，不再是占位', () => {
    const byName = Object.fromEntries(routes.filter((r) => r.name).map((r) => [r.name, r]))
    const names = [
      'teaching',
      'practice-start',
      'practice-history',
      'practice-session',
      'practice-result',
      'exam-entry',
      'exam-history',
      'exam-session',
      'exam-result',
      'analytics',
    ]

    names.forEach((name) => {
      expect(byName[name], `${name} 路由缺失`).toBeTruthy()
      // 占位页统一带 phase 标记；真实页面没有
      expect(byName[name].meta.phase, `${name} 仍是占位页`).toBeUndefined()
      expect(byName[name].meta.requiresAuth).toBe(true)
    })
  })

  it('智能助教是满屏工作台，不渲染站点页脚', () => {
    const teaching = routes.find((route) => route.name === 'teaching')

    expect(teaching.meta.hideFooter).toBe(true)
    // 其他学员页继续保留公共页脚
    expect(routes.find((route) => route.name === 'home').meta.hideFooter).toBeUndefined()
  })

  it('/practice 只做重定向，保留旧侧边栏入口可用', () => {
    const entry = routes.find((route) => route.name === 'practice')

    expect(entry.redirect).toEqual({ name: 'practice-start' })
    expect(entry.component).toBeUndefined()
    // 有真实入口页承载内容
    expect(routes.find((route) => route.name === 'practice-start').component).toBeTruthy()
  })

  it('练习与考试历史按路由固定类型，不靠前端切换', () => {
    const byName = Object.fromEntries(routes.filter((r) => r.name).map((r) => [r.name, r]))
    expect(byName['practice-history'].meta.sessionType).toBe('practice')
    expect(byName['exam-history'].meta.sessionType).toBe('chapter_exam')
    // 同一组件复用，仅靠 meta 区分
    expect(byName['practice-history'].component).toBe(byName['exam-history'].component)
    expect(byName['practice-session'].component).toBe(byName['exam-session'].component)
    expect(byName['practice-result'].component).toBe(byName['exam-result'].component)
  })

  it('后台业务页已迁出主站，主站只保留一个入口页', () => {
    const byName = Object.fromEntries(routes.filter((r) => r.name).map((r) => [r.name, r]))

    // 新后台是独立构建的单独应用（独立端口），主站不再有后台业务页
    expect(byName['admin-portal'], 'admin-portal 入口页缺失').toBeTruthy()
    expect(byName['admin-portal'].path).toBe('/admin')
    expect(byName['admin-portal'].meta.layout).toBe(LAYOUT.BLANK)
    expect(byName['admin-portal'].meta.requiresBackoffice).toBe(true)

    const removed = [
      'admin-dashboard',
      'admin-leads',
      'admin-lead-detail',
      'admin-conversations',
      'admin-conversation-detail',
      'admin-questions',
      'admin-knowledge',
      'admin-settings',
      'admin-monitor',
    ]
    removed.forEach((name) => {
      expect(byName[name], `${name} 不应再出现在主站路由`).toBeUndefined()
    })
  })

  it('已取消注册、账号绑定与后台用户/角色管理页面', () => {
    const paths = routes.map((route) => route.path)
    expect(paths).not.toContain('/register')
    expect(paths).not.toContain('/account/bind')
    expect(paths).not.toContain('/admin/users')
    expect(paths).not.toContain('/admin/roles')
    expect(paths).not.toContain('/admin/login')
  })

  it('登录只有一个入口且使用空白布局', () => {
    const loginRoutes = routes.filter((route) => route.name === 'login')
    expect(loginRoutes).toHaveLength(1)
    expect(loginRoutes[0].meta.layout).toBe(LAYOUT.BLANK)
    expect(loginRoutes[0].meta.guestOnly).toBe(true)
  })

  it('学员端页面不要求后台权限，后台页面全部要求后台身份', () => {
    studentRoutes
      .filter((route) => route.component)
      .forEach((route) => {
        expect(route.meta?.requiresBackoffice).toBeUndefined()
      })

    adminRoutes
      .filter((route) => route.component)
      .forEach((route) => {
        expect(route.meta?.requiresBackoffice).toBe(true)
      })
  })

  it('练习与考试的静态路径优先于动态作答路径', () => {
    const paths = routes.map((route) => route.path)
    // /practice/history 必须排在 /practice/session/:practiceId 之前，
    // 否则 history 会被动态段吞掉。
    expect(paths.indexOf('/practice/history')).toBeLessThan(
      paths.indexOf('/practice/session/:practiceId'),
    )
    expect(paths.indexOf('/exam/history')).toBeLessThan(paths.indexOf('/exam/session/:practiceId'))
  })
})

describe('布局解析', () => {
  it('按 meta 指定布局', () => {
    expect(resolveLayout({ path: '/', meta: { layout: LAYOUT.STUDENT } })).toBe('student')
    expect(resolveLayout({ path: '/x', meta: { layout: LAYOUT.ADMIN } })).toBe('admin')
    expect(resolveLayout({ path: '/login', meta: { layout: LAYOUT.BLANK } })).toBe('blank')
  })

  it('未声明时按路径推断', () => {
    expect(resolveLayout({ path: '/admin/questions', meta: {} })).toBe('admin')
    expect(resolveLayout({ path: '/learning/c1/v1', meta: {} })).toBe('learning')
    expect(resolveLayout({ path: '/practice', meta: {} })).toBe('student')
  })

  it('关键路由实际解析结果正确', () => {
    const byName = Object.fromEntries(routes.filter((r) => r.name).map((r) => [r.name, r]))

    expect(resolveLayout(byName.home)).toBe('student')
    expect(resolveLayout(byName.login)).toBe('blank')
    expect(resolveLayout(byName['video-learning'])).toBe('learning')
    expect(resolveLayout(byName['admin-portal'])).toBe('blank')
    expect(resolveLayout(byName['not-found'])).toBe('student')
  })
})
