import axios from 'axios'

import { ADMIN_TOKEN_KEY } from '@/utils/constants'

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
}

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api/v1',
  timeout: 30000,
  withCredentials: true,
})

request.interceptors.request.use((config) => {
  const token = localStorage.getItem(ADMIN_TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const response = error.response
    const payload = response?.data
    const status = response?.status
    const requestUrl = error.config?.url || ''

    if (
      status === 401 &&
      !requestUrl.includes('/auth/login') &&
      !requestUrl.includes('/auth/logout')
    ) {
      localStorage.removeItem(ADMIN_TOKEN_KEY)
      if (typeof unauthorizedHandler === 'function') unauthorizedHandler()
    }

    return Promise.reject({
      code: payload?.code || 'NETWORK_ERROR',
      message:
        payload?.message ||
        (error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : error.message) ||
        '网络请求失败',
      details: payload?.details,
      requestId: payload?.request_id,
      status,
    })
  },
)

export default request
