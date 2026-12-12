import request from './request'

export const sharedAuth = {
  async login(credentials) {
    const result = await request.post('/auth/login', credentials)
    localStorage.setItem('access_token', result.access_token)
    return result
  },
  me: () => request.get('/auth/me'),
  async logout() {
    try { return await request.post('/auth/logout') }
    finally { localStorage.removeItem('access_token') }
  },
  // 旧消费方仍可显式领取访客JWT；新客服可直接使用免Token通路。
  visitor: () => request.post('/auth/visitor'),
}
