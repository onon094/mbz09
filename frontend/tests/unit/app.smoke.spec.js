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
