/**
 * 错误归一：后端错误体 {code, message, details, request_id}。
 * 前端按 code 分支，不解析 message 文案。
 */
export const ERROR_CODES = {
  VALIDATION_ERROR: 'VALIDATION_ERROR',
  UNAUTHORIZED: 'UNAUTHORIZED',
  /**
   * 老师平台会话失效：本站登录仍然有效，只需重新走一次平台登录。
   * 必须与 UNAUTHORIZED 分开处理，否则一次下游失败会被升级成整站登出。
   */
  PLATFORM_SESSION_EXPIRED: 'PLATFORM_SESSION_EXPIRED',
  FORBIDDEN: 'FORBIDDEN',
  NOT_FOUND: 'NOT_FOUND',
  CONFLICT: 'CONFLICT',
  UPSTREAM_ERROR: 'UPSTREAM_ERROR',
  INTERNAL_ERROR: 'INTERNAL_ERROR',
  // 契约未含 429，前端按 HTTP 状态自行兜底，见 api-gaps G-11。
  RATE_LIMITED: 'RATE_LIMITED',
  NETWORK_ERROR: 'NETWORK_ERROR',
  TIMEOUT: 'TIMEOUT',
  MOCK_NOT_FOUND: 'MOCK_NOT_FOUND',
  UNKNOWN: 'UNKNOWN',
}

const STATUS_TO_CODE = {
  400: ERROR_CODES.VALIDATION_ERROR,
  401: ERROR_CODES.UNAUTHORIZED,
  403: ERROR_CODES.FORBIDDEN,
  404: ERROR_CODES.NOT_FOUND,
  409: ERROR_CODES.CONFLICT,
  422: ERROR_CODES.VALIDATION_ERROR,
  429: ERROR_CODES.RATE_LIMITED,
  502: ERROR_CODES.UPSTREAM_ERROR,
  500: ERROR_CODES.INTERNAL_ERROR,
}

/**
 * 统一错误对象，所有 service 抛出的都是它。
 * @returns {{code:string,message:string,status:number,details:any,requestId:string|null,raw:any}}
 */
export function normalizeError(error) {
  if (error && error.__normalized) return error

  // 已经是统一对象（Mock 内部抛出）
  if (error && error.code && error.status !== undefined && !error.isAxiosError) {
    return withFlag({
      code: error.code,
      // Error.message 不可枚举，必须显式取出，不能用展开复制。
      message: error.message || '请求失败',
      status: error.status ?? 0,
      details: error.details ?? null,
      requestId: error.requestId ?? null,
      raw: error,
    })
  }

  if (error?.isAxiosError || error?.config || error?.response) {
    const status = error.response?.status ?? 0
    const payload = error.response?.data
    const requestId =
      payload?.request_id || error.response?.headers?.['x-request-id'] || error.config?.requestId || null

    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return withFlag({
        code: ERROR_CODES.TIMEOUT,
        message: '请求超时，请稍后重试',
        status,
        details: null,
        requestId,
        raw: error,
      })
    }

    if (!error.response) {
      return withFlag({
        code: ERROR_CODES.NETWORK_ERROR,
        message: '网络异常，请检查连接后重试',
        status: 0,
        details: null,
        requestId,
        raw: error,
      })
    }

    const code = payload?.code || STATUS_TO_CODE[status] || ERROR_CODES.UNKNOWN
    return withFlag({
      code,
      message: payload?.message || `请求失败（${status}）`,
      status,
      details: payload?.details ?? null,
      requestId,
      raw: error,
    })
  }

  return withFlag({
    code: error?.code || ERROR_CODES.UNKNOWN,
    message: error?.message || '未知错误',
    status: error?.status ?? 0,
    details: error?.details ?? null,
    requestId: error?.requestId ?? null,
    raw: error,
  })
}

function withFlag(obj) {
  return Object.defineProperty(obj, '__normalized', { value: true, enumerable: false })
}

export function isUnauthorized(error) {
  return error?.code === ERROR_CODES.UNAUTHORIZED || error?.status === 401
}

/** 平台 token 失效：需要重新登录平台，但本站会话不应被清掉。 */
export function isPlatformSessionExpired(error) {
  return error?.code === ERROR_CODES.PLATFORM_SESSION_EXPIRED
}

/** 需要「去登录」的错误：本站未登录/失效，或平台会话过期。 */
export function needsLogin(error) {
  return (
    error?.code === ERROR_CODES.UNAUTHORIZED ||
    error?.code === ERROR_CODES.PLATFORM_SESSION_EXPIRED ||
    error?.status === 401
  )
}

export function isForbidden(error) {
  return error?.code === ERROR_CODES.FORBIDDEN || error?.status === 403
}
