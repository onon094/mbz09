import { mount } from '@vue/test-utils'
import { createPinia, getActivePinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import AccessGuard from '@/components/guard/AccessGuard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import Pagination from '@/components/ui/Pagination.vue'
import { ROLE } from '@/config/roles'
import { useAuthStore } from '@/stores/auth'

describe('LoadingState', () => {
  it('展示无可见文案但提供无障碍状态文本', () => {
    const wrapper = mount(LoadingState, { props: { text: '正在加载练习…' } })
    expect(wrapper.attributes('role')).toBe('status')
    expect(wrapper.find('.visually-hidden').text()).toBe('正在加载练习…')
  })
})

describe('EmptyState', () => {
  it('渲染标题、描述与操作插槽', () => {
    const wrapper = mount(EmptyState, {
      props: { title: '暂无学情数据', description: '完成练习后展示趋势' },
      slots: { default: '<button class="act">去练习</button>' },
    })

    expect(wrapper.text()).toContain('暂无学情数据')
    expect(wrapper.text()).toContain('完成练习后展示趋势')
    expect(wrapper.find('.act').exists()).toBe(true)
  })
})

describe('ErrorState', () => {
  it('展示错误文案、错误码与请求 ID，并可重试', async () => {
    const wrapper = mount(ErrorState, {
      props: {
        error: { code: 'UPSTREAM_ERROR', message: '模型服务暂不可用', requestId: 'req-9' },
      },
    })

    expect(wrapper.text()).toContain('模型服务暂不可用')
    expect(wrapper.text()).toContain('UPSTREAM_ERROR')
    expect(wrapper.text()).toContain('req-9')

    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })

  it('无错误对象时给出默认文案', () => {
    const wrapper = mount(ErrorState)
    expect(wrapper.text()).toContain('加载失败')
    expect(wrapper.text()).toContain('请稍后重试')
  })
})

describe('Pagination', () => {
  it('计算页数并标注当前页', () => {
    const wrapper = mount(Pagination, { props: { page: 2, pageSize: 20, total: 95 } })
    expect(wrapper.text()).toContain('共 95 条')
    expect(wrapper.text()).toContain('第 2 / 5 页')
    expect(wrapper.find('[aria-current="page"]').text()).toBe('2')
  })

  it('点击下一页抛出 update:page，首页禁用上一页', async () => {
    const wrapper = mount(Pagination, { props: { page: 1, pageSize: 20, total: 60 } })

    const prev = wrapper.findAll('button')[0]
    expect(prev.attributes('disabled')).toBeDefined()

    const next = wrapper.findAll('button').at(-1)
    await next.trigger('click')
    expect(wrapper.emitted('update:page')[0]).toEqual([2])
  })

  it('无数据时不渲染分页', () => {
    const wrapper = mount(Pagination, { props: { total: 0 } })
    expect(wrapper.find('nav').exists()).toBe(false)
  })
})

describe('AccessGuard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  function mountGuard(props, slots = { default: '<span class="secret">后台内容</span>' }) {
    const pinia = getActivePinia()
    return mount(AccessGuard, {
      props,
      slots,
      global: { plugins: [pinia] },
    })
  }

  it('无权限时展示兜底文案，不渲染内容', () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    const wrapper = mountGuard({ permission: 'question:write' })

    expect(wrapper.find('.secret').exists()).toBe(false)
    expect(wrapper.text()).toContain('无访问权限')
  })

  it('具备权限时渲染内容', () => {
    useAuthStore().applyMockLogin(ROLE.ADMIN)
    const wrapper = mountGuard({ permission: 'question:write' })

    expect(wrapper.find('.secret').exists()).toBe(true)
  })

  it('多权限 any 模式满足其一即可', () => {
    useAuthStore().applyMockLogin(ROLE.SALES)
    const wrapper = mountGuard({
      permission: ['admin:lead:read', 'question:write'],
    })
    expect(wrapper.find('.secret').exists()).toBe(true)
  })

  it('all 模式需全部满足', () => {
    useAuthStore().applyMockLogin(ROLE.SALES)
    const wrapper = mountGuard({
      permission: ['admin:lead:read', 'question:write'],
      mode: 'all',
    })
    expect(wrapper.find('.secret').exists()).toBe(false)
  })

  it('按角色控制展示', () => {
    useAuthStore().applyMockLogin(ROLE.TEACHER)
    const wrapper = mountGuard({ roles: [ROLE.ADMIN] })
    expect(wrapper.find('.secret').exists()).toBe(false)
  })
})
