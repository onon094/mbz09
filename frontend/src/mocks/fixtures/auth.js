/**
 * Mock 登录数据：明显虚构，仅用于 mock 模式演示。
 * 不对应任何真实老师平台账号，也不得写入真实账号密码。
 */
export const MOCK_ACCOUNT = {
  username: 'demo',
  password: 'mock1234',
}

export const MOCK_USERS = {
  student: {
    user_id: 'mock-student',
    username: 'demo',
    display_name: '演示学员',
    roles: ['student'],
  },
  teacher: {
    user_id: 'mock-teacher',
    username: 'demo-teacher',
    display_name: '演示教师',
    roles: ['teacher'],
  },
  sales: {
    user_id: 'mock-sales',
    username: 'demo-sales',
    display_name: '演示销售',
    roles: ['sales'],
  },
  admin: {
    user_id: 'mock-admin',
    username: 'demo-admin',
    display_name: '演示管理员',
    roles: ['admin'],
  },
}

export function mockTokenOf(role) {
  return `mock.${role}`
}
