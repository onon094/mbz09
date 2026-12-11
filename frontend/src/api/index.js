/**
 * 接口层统一出口。组件只从这里取 service，不写 URL。
 * 按业务分文件：auth、learning、sales、teaching、practice、analytics、admin。
 * 当前可用：auth（原平台账号登录映射）、learning（课程与学习进度）、health，
 * 三者端点均待后端定稿，集中在 config/endpoints.js。
 */
import request, { BASE_URL } from './client'
import { authApi } from './auth'
import { ERROR_CODES, normalizeError } from './error'
import { healthApi } from './health'
import { COURSE_STATUS, learningApi } from './learning'

export { request, BASE_URL, ERROR_CODES, normalizeError, authApi, healthApi, learningApi, COURSE_STATUS }

export default request
