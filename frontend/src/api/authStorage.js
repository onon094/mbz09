/**
 * 认证载体抽象。
 *
 * 现阶段保存老师平台登录返回的 token（平台有效期 7 天），
 * 因此用 localStorage 持久化：关闭浏览器后再次进入无需重复登录。
 * 可用 VITE_TOKEN_PERSIST=false 关闭持久化（只留内存，适合共用设备）。
 *
 * 预留 HttpOnly Cookie 模式：该模式下不注入 Authorization，由浏览器携带凭证。
 *
 * 说明：账号来自老师平台授权，本平台不保存账号密码，只保存平台签发的凭证。
 */
const TOKEN_KEY = 'mbz.access_token'
/**
 * 老师平台凭证独立存放。
 *
 * 本站 JWT 与平台 token 是两套完全不同的凭证：
 * - 平台 token → 请求头 `token`，喂给 www.mbz-edu.cn；
 * - 本站 JWT → `Authorization: Bearer`，喂给 /api/v1。
 * 早期版本把平台 token 写进 TOKEN_KEY，导致所有业务接口 401，这里拆开并保留旧值兜底。
 */
const PLATFORM_TOKEN_KEY = 'mbz.platform_token'

const AUTH_MODE = import.meta.env.VITE_AUTH_MODE === 'cookie' ? 'cookie' : 'bearer'
const PERSIST = import.meta.env.VITE_TOKEN_PERSIST !== 'false'

let memoryToken = null
let memoryPlatformToken = null

function readStorage() {
  if (!PERSIST) return null
  try {
    return window.localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

function writeStorage(value) {
  if (!PERSIST) return
  try {
    if (value) window.localStorage.setItem(TOKEN_KEY, value)
    else window.localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* 隐私模式下忽略，退化为内存存储 */
  }
}

export const authStorage = {
  mode: AUTH_MODE,
  usesBearer: AUTH_MODE === 'bearer',

  getToken() {
    if (memoryToken) return memoryToken
    memoryToken = readStorage()
    return memoryToken
  },

  setToken(token) {
    memoryToken = token || null
    writeStorage(memoryToken)
  },

  clearToken() {
    memoryToken = null
    writeStorage(null)
  },

  /** 老师平台凭证（课程/视频等直连接口使用）。 */
  getPlatformToken() {
    if (memoryPlatformToken) return memoryPlatformToken
    try {
      memoryPlatformToken = window.localStorage.getItem(PLATFORM_TOKEN_KEY)
    } catch {
      memoryPlatformToken = null
    }
    return memoryPlatformToken
  },

  setPlatformToken(token) {
    memoryPlatformToken = token || null
    try {
      if (token) window.localStorage.setItem(PLATFORM_TOKEN_KEY, token)
      else window.localStorage.removeItem(PLATFORM_TOKEN_KEY)
    } catch {
      /* 隐私模式忽略 */
    }
  },

  clearPlatformToken() {
    this.setPlatformToken(null)
  },
}

export { AUTH_MODE }
