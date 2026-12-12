/**
 * 接口层统一出口。组件只从这里取 service，不写 URL。
 *
 * 数据来源分两类，不要混用：
 * - 老师平台（platform）：登录、用户、课程、视频，请求头 `token`，直连 www.mbz-edu.cn；
 * - 本系统后端（其余）：Bearer + `/api/v1`，契约见各模块前端需求文档。
 */
import request, { BASE_URL } from './client'
import { LEAD_STATUS, LEAD_STATUS_LABELS, adminApi } from './admin'
import { analyticsApi } from './analytics'
import { authApi } from './auth'
import { courseSource } from './courseSource'
import { ERROR_CODES, normalizeError } from './error'
import { healthApi } from './health'
import { COURSE_STATUS, learningApi } from './learning'
import { platformApi } from './platform'
import { practiceApi, setPracticeIdentity } from './practice'
import { ensurePracticeToken, practiceToken } from './practiceToken'
import { salesApi } from './sales'
import { teachingApi } from './teaching'

export {
  request,
  BASE_URL,
  ERROR_CODES,
  normalizeError,
  authApi,
  healthApi,
  learningApi,
  platformApi,
  courseSource,
  salesApi,
  teachingApi,
  practiceApi,
  practiceToken,
  ensurePracticeToken,
  setPracticeIdentity,
  analyticsApi,
  adminApi,
  LEAD_STATUS,
  LEAD_STATUS_LABELS,
  COURSE_STATUS,
}

export default request

export { sharedAuth } from './shared-auth'
