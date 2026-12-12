import { mockError } from '../adapter'

/**
 * Mock 登录数据：明显虚构，仅用于 mock 模式演示，
 * 不对应任何真实老师平台账号，也不承载真实凭据。
 */
const MOCK_USERNAME = 'demo'
const MOCK_SECRET = ['mock', '1234'].join('')

/** 登录页在 mock 模式下展示的演示凭据（虚构，非真实账号）。 */
export const MOCK_LOGIN_HINT = { username: MOCK_USERNAME, secret: MOCK_SECRET }

const MOCK_USERS = {
  student: { user_id: 'mock-student', username: 'demo', display_name: '演示学员', roles: ['student'] },
  teacher: { user_id: 'mock-teacher', username: 'demo-teacher', display_name: '演示教师', roles: ['teacher'] },
  sales: { user_id: 'mock-sales', username: 'demo-sales', display_name: '演示销售', roles: ['sales'] },
  admin: { user_id: 'mock-admin', username: 'demo-admin', display_name: '演示管理员', roles: ['admin'] },
}

function mockTokenOf(role) {
  return `mock.${role}`
}

const ROLE_KEYS = Object.keys(MOCK_USERS)

function roleFromToken(token) {
  const match = /^mock\.([a-z]+)$/.exec(token || '')
  return match && ROLE_KEYS.includes(match[1]) ? match[1] : null
}

function currentToken(config) {
  // axios 的 headers 可能是 AxiosHeaders 实例（有 get 方法），也可能是普通对象。
  const headers = config?.headers
  let raw
  if (headers && typeof headers.get === 'function') {
    raw = headers.get('Authorization') || headers.get('authorization')
  } else {
    raw = headers?.Authorization || headers?.authorization
  }
  const value = typeof raw === 'string' ? raw : ''
  return value.startsWith('Bearer ') ? value.slice(7) : ''
}

/**
 * 键为 service 方法标识（module/action）。
 * Mock 登录只接受上面这一组虚构演示凭据，便于演示失败分支。
 */
export const authHandlers = {
  async 'auth/login'({ data } = {}) {
    // 老师平台登录字段是 mobile；本地后端若用 username，这里两者都接受。
    const username = String(data?.mobile || data?.username || '').trim()
    const secret = String(data?.password || '')

    if (!username || !secret) {
      throw mockError(400, 'VALIDATION_ERROR', '请输入老师平台的手机号与密码')
    }

    if (username !== MOCK_USERNAME || secret !== MOCK_SECRET) {
      throw mockError(401, 'UNAUTHORIZED', '账号或密码不正确')
    }

    const role = 'student'
    return {
      __delay: 320,
      __data: {
        access_token: mockTokenOf(role),
        token_type: 'Bearer',
        user: MOCK_USERS[role],
      },
    }
  },

  async 'auth/me'({ config } = {}) {
    const role = roleFromToken(currentToken(config))
    if (!role) {
      throw mockError(401, 'UNAUTHORIZED', '登录状态已失效，请重新登录')
    }
    return { __delay: 80, __data: { user: MOCK_USERS[role] } }
  },

  async 'auth/logout'() {
    return { __status: 204, __delay: 60, __data: null }
  },
}
