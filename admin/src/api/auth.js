import request from './request'

export const authApi = {
  login: (credentials) => request.post('/auth/login', credentials),
  me: () => request.get('/auth/me'),
  logout: () => request.post('/auth/logout'),
}
