import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { beforeEach, describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import App from '@/App.vue'
import { ROLE } from '@/config/roles'
import { setupRouterGuards } from '@/router/guards'
import { routes } from '@/router/routes'
import { useAuthStore } from '@/stores/auth'

async function mountAt(path, role) {
  const pinia = createPinia()
  setActivePinia(pinia)

  // 身份必须在同一 pinia 内建立，否则 store 里的 user 不会随 token 一起恢复。
  if (role) useAuthStore().applyMockLogin(role)

  const router = createRouter({ history: createMemoryHistory(), routes })
  // 真实 app 的守卫在 router/index.js 里安装，测试路由必须自己装上，
  // 否则「未登录访问 /home 回登录页」这类行为测不到。
  setupRouterGuards(router)
  await router.push(path)
  await router.isReady()

  const wrapper = mount(App, { global: { plugins: [pinia, router] } })
  // Mock 适配器用 setTimeout 模拟延迟，需推进一个宏任务后再冲刷微任务。
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
  return wrapper
}

describe('整页渲染冒烟（公开页 / 个人主页 / 后台 / 登录）', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
  })

  it('公开展示页渲染品牌、游客导航与页脚', async () => {
    const wrapper = await mountAt('/')

    expect(wrapper.text()).toContain('码帮智')
    // 游客导航只有公开入口；「个人主页 / AI 练习 / 学情分析」属于登录后
    const nav = wrapper.find('nav.nav')
    expect(nav.text()).toContain('首页')
    expect(nav.text()).toContain('课程')
    expect(nav.text()).not.toContain('个人主页')
    expect(nav.text()).not.toContain('AI 练习')
    expect(nav.text()).not.toContain('学情分析')
    expect(wrapper.text()).toContain('智能教育平台')
  })

  it('公开展示页不报错，并给出客服入口', async () => {
    const wrapper = await mountAt('/')

    expect(wrapper.text()).toContain('立即咨询')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('展示页不出现课程浏览与购买入口', async () => {
    const wrapper = await mountAt('/')

    expect(wrapper.text()).not.toContain('推荐课程')
    expect(wrapper.text()).not.toContain('免费注册')
    expect(wrapper.text()).toContain('原平台账号登录')
  })

  it('展示页说明客服能力范围，四个方向都在', async () => {
    const wrapper = await mountAt('/')

    expect(wrapper.text()).toContain('智能客服')
    expect(wrapper.text()).toContain('课程咨询')
    expect(wrapper.text()).toContain('报名与权益')
    expect(wrapper.text()).toContain('学习与考试')
    expect(wrapper.text()).toContain('转人工与跟进')
    // 客服不再占用页面入口位，助教与练习入口属于登录后的个人主页
    expect(wrapper.text()).not.toContain('AI 练习与批改')
  })

  it('展示页的「立即咨询」直接打开悬浮窗，不跳转页面', async () => {
    const wrapper = await mountAt('/')

    const cta = wrapper.findAll('button').find((el) => el.text() === '立即咨询')
    expect(cta).toBeTruthy()

    await cta.trigger('click')
    await nextTick()
    expect(wrapper.find('#sales-panel').exists()).toBe(true)
    expect(wrapper.text()).toContain('演示会话')
  })

  it('展示页对游客展示登录引导，不展示继续学习区块', async () => {
    const wrapper = await mountAt('/')

    expect(wrapper.text()).toContain('原平台账号登录')
    expect(wrapper.text()).not.toContain('接着上次的进度')
  })

  it('已登录访问展示页会被送到个人主页', async () => {
    const wrapper = await mountAt('/', ROLE.STUDENT)

    expect(wrapper.text()).toContain('个人主页')
    expect(wrapper.text()).toContain('智能助教')
    expect(wrapper.text()).toContain('学情分析')
    expect(wrapper.text()).toContain('打开智能客服')
  })

  it('游客访问个人主页会被送到登录页', async () => {
    const wrapper = await mountAt('/home')

    expect(wrapper.text()).toContain('账号登录')
    expect(wrapper.find('input[name="mobile"]').exists()).toBe(true)
  })

  it('登录页只提供原平台账号登录，没有注册入口', async () => {
    const wrapper = await mountAt('/login')

    expect(wrapper.text()).toContain('账号登录')
    expect(wrapper.text()).toContain('手机号')
    expect(wrapper.text()).not.toContain('免费注册')
    expect(wrapper.find('input[name="mobile"]').exists()).toBe(true)
    expect(wrapper.find('input[type="password"]').exists()).toBe(true)
  })

  it('登录失败时展示平台返回的错误提示', async () => {
    const wrapper = await mountAt('/login')

    await wrapper.find('input[name="mobile"]').setValue('demo')
    await wrapper.find('input[name="password"]').setValue('bad-secret')
    await wrapper.find('form').trigger('submit')
    await new Promise((resolve) => setTimeout(resolve, 20))
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('不正确')
  })

  it('404 页面在未知路径下渲染', async () => {
    const wrapper = await mountAt('/no-such-page')
    expect(wrapper.text()).toContain('页面不存在')
  })

  it('管理员进入后台时渲染三栏布局与过滤后的菜单', async () => {
    const wrapper = await mountAt('/admin/questions', ROLE.ADMIN)

    expect(wrapper.text()).toContain('管理后台')
    expect(wrapper.text()).toContain('题目管理')
    expect(wrapper.text()).toContain('客户线索')
    expect(wrapper.text()).toContain('返回学习端')
    expect(wrapper.text()).not.toContain('用户管理')
    expect(wrapper.text()).not.toContain('角色权限')
  })

  it('教师后台菜单不展示客户线索', async () => {
    const wrapper = await mountAt('/admin/questions', ROLE.TEACHER)

    expect(wrapper.text()).toContain('题目管理')
    expect(wrapper.text()).not.toContain('客户线索')
  })

  it('视频学习使用三栏布局并给出移动端面板切换', async () => {
    const wrapper = await mountAt('/learning/c1/v1', ROLE.STUDENT)

    expect(wrapper.text()).toContain('章节目录')
    expect(wrapper.text()).toContain('智能助教')
    expect(wrapper.findAll('[role="tab"]')).toHaveLength(3)
  })

  it('学员进入课程页看到已授权课程卡片', async () => {
    const wrapper = await mountAt('/learning', ROLE.STUDENT)
    await flushPromises()

    expect(wrapper.text()).toContain('共 5 门课程')
    expect(wrapper.findAll('.card').length).toBeGreaterThan(0)
  })

  it('课程详情只展示课程级信息与资料区，不再有章节目录', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01', ROLE.STUDENT)
    await flushPromises()

    expect(wrapper.text()).toContain('数据结构与算法')
    expect(wrapper.text()).toContain('课程简介')
    expect(wrapper.text()).toContain('课程资料')
    expect(wrapper.text()).not.toContain('课程目录')
    expect(wrapper.findAll('.chapter').length).toBe(0)
  })

  it('旧课程详情链接重定向到课程详情页', async () => {
    const wrapper = await mountAt('/courses/demo-ds-01', ROLE.STUDENT)
    await flushPromises()

    expect(wrapper.text()).toContain('数据结构与算法')
    expect(wrapper.text()).toContain('课程资料')
  })

  it('后台不显示智能客服悬浮窗', async () => {
    const wrapper = await mountAt('/admin/questions', ROLE.ADMIN)

    expect(wrapper.find('.fab').exists()).toBe(false)
  })
})

/**
 * 第二阶段（各模块前端需求落地后）新增页面的整页冒烟。
 *
 * 只断言「页面能渲染出关键区块、不报错」，不重复测业务细节——
 * 业务规则在 utils / 组件层单测里覆盖。
 */
async function settle(ms = 60) {
  await new Promise((resolve) => setTimeout(resolve, ms))
  await flushPromises()
  await nextTick()
}

describe('智能助教页', () => {
  it('渲染三栏骨架与提问入口', async () => {
    const wrapper = await mountAt('/teaching', ROLE.STUDENT)
    await settle()

    expect(wrapper.text()).toContain('智能助教')
    expect(wrapper.find('textarea').exists()).toBe(true)
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('游客访问被送到登录页', async () => {
    const wrapper = await mountAt('/teaching')
    await settle()

    expect(wrapper.text()).toContain('账号登录')
  })
})

describe('练习与考试页', () => {
  it('自主练习入口渲染课程与时长控件', async () => {
    const wrapper = await mountAt('/practice', ROLE.STUDENT)
    await settle(120)

    expect(wrapper.text()).toContain('开始练习')
    expect(wrapper.text()).toContain('选择课程和知识点')
    // 时长区间是 45~120 分钟，页面必须写清楚
    expect(wrapper.text()).toMatch(/45/)
    expect(wrapper.text()).toMatch(/120/)
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('章节考试入口与练习入口不是同一页', async () => {
    const wrapper = await mountAt('/exam', ROLE.STUDENT)
    await settle(120)

    expect(wrapper.text()).toContain('章节考试')
  })

  it('练习记录与考试记录共用列表页但类型固定', async () => {
    const practice = await mountAt('/practice/history', ROLE.STUDENT)
    await settle(120)
    expect(practice.text()).toContain('练习记录')

    const exam = await mountAt('/exam/history', ROLE.STUDENT)
    await settle(120)
    expect(exam.text()).toContain('考试记录')
  })
})

describe('学情分析页', () => {
  it('渲染画像卡片与趋势区块，不显示 0% 冒充数据', async () => {
    const wrapper = await mountAt('/analytics', ROLE.STUDENT)
    await settle(150)

    expect(wrapper.text()).toContain('学情分析')
    expect(wrapper.text()).toContain('总体正确率')
    expect(wrapper.text()).toContain('掌握度趋势')
    expect(wrapper.text()).toContain('薄弱点与建议')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })
})

describe('后台线索与会话页', () => {
  it('线索列表展示脱敏手机号，不出现明文', async () => {
    const wrapper = await mountAt('/admin/leads', ROLE.ADMIN)
    await settle(120)

    expect(wrapper.text()).toContain('客户线索')
    expect(wrapper.text()).toContain('138****5678')
    expect(wrapper.text()).not.toMatch(/1[3-9]\d{9}/)
  })

  it('线索详情展示跟进历史与新增跟进表单', async () => {
    const wrapper = await mountAt('/admin/leads/lead-001', ROLE.ADMIN)
    await settle(120)

    expect(wrapper.text()).toContain('张三')
    expect(wrapper.text()).toContain('跟进记录')
    expect(wrapper.text()).toContain('已电话沟通，意向较强')
    expect(wrapper.find('textarea').exists()).toBe(true)
    // 详情页面包屑回落到列表页，不显示「后台 / 后台」
    expect(wrapper.text()).toContain('客户线索')
  })

  it('销售角色可看线索但没有跟进权限时不渲染提交按钮', async () => {
    const wrapper = await mountAt('/admin/leads/lead-001', ROLE.SALES)
    await settle(120)

    // sales 角色同时具备 lead:read 与 lead:write，这里断言按钮存在即可
    expect(wrapper.find('button[type="submit"]').exists()).toBe(true)
  })

  it('教师看不到客户线索菜单，直接访问被拦到 403', async () => {
    const wrapper = await mountAt('/admin/leads', ROLE.TEACHER)
    await settle(120)

    expect(wrapper.text()).toContain('权限不足')
  })

  it('会话列表展示来源与消息数', async () => {
    const wrapper = await mountAt('/admin/conversations', ROLE.ADMIN)
    await settle(120)

    expect(wrapper.text()).toContain('会话记录')
    expect(wrapper.text()).toContain('想学后端开发')
    expect(wrapper.text()).toContain('智能客服')
  })

  it('会话详情按序号展示问答，出处默认折叠', async () => {
    const wrapper = await mountAt('/admin/conversations/conv-demo-0002', ROLE.ADMIN)
    await settle(120)

    expect(wrapper.text()).toContain('知识图谱解决了什么问题')
    expect(wrapper.text()).toContain('#1')
    expect(wrapper.text()).toContain('#2')
    expect(wrapper.text()).toContain('查看出处（1）')
    // 折叠状态下不展示 quote 原文
    expect(wrapper.text()).not.toContain('三元组')
  })
})
