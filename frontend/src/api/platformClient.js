/**
 * 老师平台直连客户端（唯一入口）。
 *
 * 契约来源：老师平台自身前端代码的实际调用方式，不是推测。
 * - 认证：请求头 `token` = 登录返回的 `data.token`（平台用 cookie 存 gj_token 后再注入该头）
 * - 响应：统一 envelope `{ success, code, message, data }`，code 20000 为成功
 * - 失败：code 20001 为业务失败（message 可直接展示给用户）
 * - 失效：code 20081 / 20003 表示会话失效，需重新登录
 * - CORS：平台已返回 Access-Control-Allow-Origin: *，并允许 content-type 与 token 头
 *
 * 这个实例独立于 api/client.js：
 * client.js 面向本系统后端（Bearer + /api/v1），本文件面向老师平台（header token + 平台域名）。
 * 两者混用会把平台 token 当成 Bearer 发给本系统后端，因此必须分开。
 */
import axios from 'axios'

import { PLATFORM_BASE_URL, PLATFORM_CODE } from '@/config/endpoints'

import { authStorage } from './authStorage'

const TIMEOUT = Number(import.meta.env.VITE_PLATFORM_TIMEOUT || 30000)

/** 会话失效类业务码，页面据此提示重新登录。 */
const SESSION_CODES = [PLATFORM_CODE.SESSION_EXPIRED, PLATFORM_CODE.LOGIN_REQUIRED]

/** 清理平台凭证并广播失效事件。
 *
 * 只清平台 token，绝不动本站 JWT：平台会话过期不代表本站登录失效
 * （本地账号登录时根本没有平台凭证），把 JWT 一起清掉会把用户踢下线。
 */
function clearSession() {
  authStorage.clearPlatformToken()
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('mbz:platform-expired'))
  }
}

/**
 * 构造归一化错误。
 * 保留平台原始 message 与业务码，页面可直接展示，不做二次翻译。
 */
function platformError(message, { code = 'PLATFORM_ERROR', status = 0 } = {}) {
  const error = new Error(message || '老师平台请求失败')
  error.code = code
  error.status = status
  // 标记为已归一化：api/error.js 遇到该标记会原样透传，不再二次包装。
  error.__normalized = true
  return error
}

export const platformClient = axios.create({
  baseURL: PLATFORM_BASE_URL,
  timeout: TIMEOUT,
  headers: { 'Content-Type': 'application/json' },
})

platformClient.interceptors.request.use((config) => {
  // 只发平台 token；没有就留空，由平台返回 20081，界面提示「平台授权已过期」。
  const token = authStorage.getPlatformToken()
  if (token) config.headers.token = token
  return config
})

platformClient.interceptors.response.use(
  (response) => {
    const body = response.data

    // 平台所有业务接口都返回 envelope；拿不到 envelope 说明命中了网关错误页。
    if (!body || typeof body !== 'object' || typeof body.code === 'undefined') {
      throw platformError(
        `老师平台返回了无法识别的响应（HTTP ${response.status}），请稍后重试`,
        { code: 'PLATFORM_BAD_RESPONSE', status: response.status },
      )
    }

    if (body.success === false || body.code !== PLATFORM_CODE.OK) {
      // 会话失效发生在 HTTP 200 里，必须在成功分支处理：
      // 在这里 throw 不会再回到下面的 rejected 回调。
      if (SESSION_CODES.includes(body.code)) clearSession()

      throw platformError(body.message || '老师平台拒绝了本次请求', {
        code: body.code,
        status: response.status,
      })
    }

    return body.data ?? {}
  },
  (error) => {
    const status = error.response?.status
    const body = error.response?.data
    const code = body?.code

    if (SESSION_CODES.includes(code)) clearSession()

    const message =
      body?.message ||
      (status === 405
        ? '该老师平台接口不接受当前的请求方式，请确认接口方法'
        : status
          ? `老师平台接口返回 HTTP ${status}`
          : `无法连接老师平台（${PLATFORM_BASE_URL}），请检查网络或跨域设置`)

    throw platformError(message, { code: code ?? 'PLATFORM_NETWORK', status })
  },
)

export default platformClient
