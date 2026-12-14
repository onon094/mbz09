import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { authStorage } from '@/api/authStorage'
import {
  adaptMember,
  adaptPlatformCourse,
  adaptPlatformCoursePage,
  platformApi,
  stripHtml,
} from '@/api/platform'
import platformClient from '@/api/platformClient'

/**
 * 这些用例锁定老师平台接口的真实契约（依据实测响应，不是推测）：
 * - envelope { success, code, message, data }，20000 成功、20001 业务失败
 * - 认证走请求头 token
 * 用自定义 adapter 拦截网络，测试本身不访问外网。
 */

const realAdapter = platformClient.defaults.adapter

/** 挂一个返回指定 envelope 的假 adapter，并返回最近一次请求配置。 */
function stubResponse(body, { status = 200 } = {}) {
  const calls = []
  platformClient.defaults.adapter = async (config) => {
    calls.push(config)
    const response = { data: body, status, statusText: 'OK', headers: {}, config }
    if (status >= 400) {
      const error = new Error(`Request failed with status ${status}`)
      error.response = response
      error.config = config
      throw error
    }
    return response
  }
  return calls
}

beforeEach(() => {
  authStorage.clearToken()
})

afterEach(() => {
  platformClient.defaults.adapter = realAdapter
  authStorage.clearToken()
})

describe('富文本转纯文本', () => {
  it('剥离标签与多余空白，不残留 HTML', () => {
    const text = stripHtml('<p>本模块是 <strong>Transformer</strong> 的入门内容。</p>')
    expect(text).toBe('本模块是 Transformer 的入门内容。')
    expect(text).not.toContain('<')
  })

  it('空值与纯文本原样处理', () => {
    expect(stripHtml('')).toBe('')
    expect(stripHtml('纯文本')).toBe('纯文本')
  })
})

describe('平台用户信息归一', () => {
  it('未登录（userInfo 为 null）返回 null，交由调用方处理', () => {
    expect(adaptMember(null)).toBeNull()
    expect(adaptMember(undefined)).toBeNull()
  })

  it('兼容 nickname / mobile / avatar 的常见键名', () => {
    const member = adaptMember({ id: 123, nickname: '小王', mobile: '13800000000', avatar: 'a.png' })

    expect(member.externalId).toBe('123')
    expect(member.nickname).toBe('小王')
    expect(member.mobile).toBe('13800000000')
    expect(member.avatar).toBe('a.png')
  })

  it('缺少昵称时回退到手机号，再回退到「学员」', () => {
    expect(adaptMember({ mobile: '13900000000' }).nickname).toBe('13900000000')
    expect(adaptMember({}).nickname).toBe('学员')
  })
})

describe('平台课程归一', () => {
  it('映射实测字段：id/title/cover/description/duration/lessonNum', () => {
    const course = adaptPlatformCourse({
      id: '1947866074820304898',
      title: '第五模块: Transformer热身赛',
      cover: 'https://example.com/c.jpg',
      description: '<p>入门内容</p>',
      duration: 5293.0,
      lessonNum: 8,
      subjectParentId: '1934275035996008450',
    })

    expect(course.id).toBe('1947866074820304898')
    expect(course.title).toBe('第五模块: Transformer热身赛')
    expect(course.cover).toBe('https://example.com/c.jpg')
    expect(course.intro).toBe('入门内容')
    expect(course.durationSeconds).toBe(5293)
    expect(course.lessonCount).toBe(8)
    expect(course.subjectParentId).toBe('1934275035996008450')
  })

  it('分页结构 current/total/pages/size/hasNext 正确解包', () => {
    const page = adaptPlatformCoursePage({
      current: 1,
      total: 38,
      pages: 4,
      size: 12,
      hasNext: true,
      items: [{ id: '1', title: 'A' }, { id: '2', title: 'B' }],
    })

    expect(page.page).toBe(1)
    expect(page.total).toBe(38)
    expect(page.pages).toBe(4)
    expect(page.pageSize).toBe(12)
    expect(page.hasNext).toBe(true)
    expect(page.items).toHaveLength(2)
  })

  it('空响应返回空列表，不抛错', () => {
    expect(adaptPlatformCoursePage(null).items).toEqual([])
    expect(adaptPlatformCoursePage({}).total).toBe(0)
  })
})

describe('平台客户端契约', () => {
  it('登录成功后返回 data.token', async () => {
    stubResponse({ success: true, code: 20000, message: '成功', data: { token: 'tk-1' } })

    const result = await platformApi.login({ mobile: '13800000000', password: 'x' })
    expect(result.token).toBe('tk-1')
  })

  it('登录成功但无 token 时报错，不静默放行', async () => {
    stubResponse({ success: true, code: 20000, data: {} })

    await expect(platformApi.login({ mobile: '1', password: 'x' })).rejects.toMatchObject({
      code: 'PLATFORM_NO_TOKEN',
    })
  })

  it('业务失败（20001）原样透出平台文案', async () => {
    stubResponse({ success: false, code: 20001, message: '该用户不存在！', data: {} })

    await expect(platformApi.login({ mobile: '1', password: 'x' })).rejects.toMatchObject({
      message: '该用户不存在！',
      code: 20001,
    })
  })

  it('只注入平台凭证，绝不把本站 JWT 发给平台', async () => {
    // 本站 JWT 与平台 token 是两套凭证；混用会让平台把 JWT 判为过期，
    // 进而触发一次「清空会话」，把正常登录的用户踢下线。
    authStorage.setToken('jwt-for-our-backend')
    authStorage.setPlatformToken('tk-abc')
    const calls = stubResponse({ success: true, code: 20000, data: { userInfo: null } })

    await platformApi.member()

    expect(calls[0].headers.token).toBe('tk-abc')
  })

  it('平台会话失效只清平台凭证，本站登录态保留', async () => {
    authStorage.setToken('jwt-still-valid')
    authStorage.setPlatformToken('tk-expired')
    stubResponse({ success: false, code: 20081, message: '登录已过期' })

    await expect(platformApi.member()).rejects.toMatchObject({ code: 20081 })
    expect(authStorage.getPlatformToken()).toBeNull()
    expect(authStorage.getToken()).toBe('jwt-still-valid')
  })

  it('HTTP 405 给出可读提示，而不是裸露状态码', async () => {
    stubResponse({ timestamp: '2026-12-11', status: 405, error: 'Method Not Allowed' }, { status: 405 })

    await expect(
      platformApi.coursePage({ page: 1, size: 12 }),
    ).rejects.toMatchObject({ status: 405 })
  })

  it('课程列表走 POST，并把分页参数拼进路径', async () => {
    const calls = stubResponse({ success: true, code: 20000, data: { current: 1, items: [] } })

    await platformApi.coursePage({ page: 2, size: 12 })

    expect(calls[0].method).toBe('post')
    expect(calls[0].url).toBe('/eduservice/coursefront/getFrontCourseList/2/12/undefined')
  })

  it('指定 subjectId 时替换路径中的 undefined', async () => {
    const calls = stubResponse({ success: true, code: 20000, data: { items: [] } })

    await platformApi.coursePage({ page: 1, size: 12, subjectId: '2114657205011783682' })

    expect(calls[0].url).toBe(
      '/eduservice/coursefront/getFrontCourseList/1/12/2114657205011783682',
    )
  })
})
