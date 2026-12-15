import axios from 'axios'

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api/v1',
  timeout: 60000,
  withCredentials: true, // 免Token客服复用服务端访客Cookie
})

// 统一注入 token
request.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 统一错误处理：后端错误体为 { code, message, request_id }
request.interceptors.response.use(
  (res) => res.data,
  (error) => {
    const payload = error.response?.data
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
    }
    return Promise.reject({
      code: payload?.code || 'NETWORK_ERROR',
      message: payload?.message || error.message,
      requestId: payload?.request_id,
      status: error.response?.status,
    })
  },
)

export default request

export { request }
