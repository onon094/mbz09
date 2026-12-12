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

const AUTH_MODE = import.meta.env.VITE_AUTH_MODE === 'cookie' ? 'cookie' : 'bearer'
const PERSIST = import.meta.env.VITE_TOKEN_PERSIST !== 'false'

let memoryToken = null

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
}

export { AUTH_MODE }
