/**
 * 端点集中配置（唯一来源）。
 *
 * 这里区分两类端点，不要混用：
 *
 * 1. 老师平台端点（PLATFORM 前缀）：已实测确认，前端直连。
 *    依据是老师平台自身前端代码（/_nuxt/fa96987.js、/_nuxt/d10ee56.js）的实际调用方式：
 *    - 认证用请求头 `token`，值为登录返回的 `data.token`，不是 Authorization Bearer；
 *    - 统一响应 envelope 为 `{ success, code, message, data }`；
 *    - 平台已开放 CORS（Access-Control-Allow-Origin: *，允许 content-type 与 token 头），
 *      因此浏览器可以直连，无需本系统后端代理。
 *
 * 2. 本系统端点（AUTH 与 LEARNING 两组）：后端尚未实现的占位路径，保留给后续后端接管使用。
 *    接入后端代理时只改 USE_PLATFORM_DIRECT 开关，页面无需改动。
 */

/** 老师平台基地址（可用环境变量覆盖，便于换测试环境）。 */
export const PLATFORM_BASE_URL =
  import.meta.env.VITE_PLATFORM_BASE_URL || 'https://www.mbz-edu.cn'

/**
 * 老师平台端点。
 *
 * 实测结论（2026-12-11 逐个探测所得，非推测）：
 * - login        POST  /educenter/member/login          body { mobile, password }
 * - memberInfo   GET   /educenter/member/getMemberInfo  header token
 * - courseList   POST  /eduservice/coursefront/getFrontCourseList/{page}/{size}/{subjectId}
 *                       subjectId 传 undefined 表示「全部课程」；同名接口用 GET 会返回 405
 */
export const PLATFORM_ENDPOINTS = {
  login: '/educenter/member/login',
  memberInfo: '/educenter/member/getMemberInfo',
  isLogin: '/educenter/member/isLogin',

  /**
   * 分页课程列表。
   * @param {number} page 页码，从 1 开始
   * @param {number} size 每页条数
   * @param {string|number|null} subjectId 科目/模块 ID；为空时按平台约定传字符串 undefined
   */
  courseList: (page = 1, size = 12, subjectId = null) =>
    `/eduservice/coursefront/getFrontCourseList/${page}/${size}/${subjectId ?? 'undefined'}`,

  /**
   * 我的课程（已授权课程）。
   * 实测：无 token 时返回 code 20081「登陆凭证过期」，GET 返回 405，必须 POST + `token` 头。
   * @param {number} page 页码
   * @param {number} size 每页条数（平台上限 100）
   */
  myCourses: (page = 1, size = 100) =>
    `/eduservice/coursefront/getUsersCourseList/${page}/${size}`,

  /**
   * 课程视频列表（含章节、时长、正文、摘要）。
   * 实测：同样要求 token，GET 返回 405。响应 items 字段：
   * videoSourceId / chapterId / title / duration / courseDocument / summary。
   * @param {string|number} courseId 课程 ID
   */
  videoList: (courseId, page = 1, size = 100) =>
    `/eduvod/video/getFrontVideoList/${courseId}/${page}/${size}`,
}

/**
 * 本系统后端业务端点（`/api/v1` 相对路径）。
 *
 * 一次集中登记，页面与 api 层不写裸 URL。
 * 路径与字段以各模块交付的前端需求文档为准（2026-12-12 版）。
 */
export const API_ENDPOINTS = {
  sales: {
    chat: '/sales/chat',
  },

  teaching: {
    ask: '/teaching/ask',
    askStream: '/teaching/ask/stream',
    feedback: '/teaching/feedback',
    conversations: '/teaching/conversations',
    conversation: (conversationId) =>
      `/teaching/conversations/${encodeURIComponent(conversationId)}`,
    messages: (conversationId) =>
      `/teaching/conversations/${encodeURIComponent(conversationId)}/messages`,
    documentContent: (documentId) =>
      `/teaching/documents/${encodeURIComponent(documentId)}/content`,
  },

  practice: {
    sessions: '/practice/sessions',
    inProgress: '/practice/sessions/in-progress',
    session: (practiceId) => `/practice/sessions/${encodeURIComponent(practiceId)}`,
    answers: (practiceId) => `/practice/sessions/${encodeURIComponent(practiceId)}/answers`,
  },

  analytics: {
    profile: (studentId) => `/analytics/students/${encodeURIComponent(studentId)}/profile`,
    trend: (studentId) => `/analytics/students/${encodeURIComponent(studentId)}/trend`,
    weaknesses: (studentId) => `/analytics/students/${encodeURIComponent(studentId)}/weaknesses`,
  },

  admin: {
    leads: '/admin/leads',
    lead: (leadId) => `/admin/leads/${encodeURIComponent(leadId)}`,
    followUps: (leadId) => `/admin/leads/${encodeURIComponent(leadId)}/follow-ups`,
    conversations: '/admin/conversations',
    conversation: (conversationId) =>
      `/admin/conversations/${encodeURIComponent(conversationId)}`,
  },

  /** 开发环境演示用练习 Token 发放（仅 dev 后端提供，正式环境不存在）。 */
  devSession: '/dev/session',
}

/** 平台业务码（实测：成功 20000，业务失败 20001）。 */
export const PLATFORM_CODE = {
  OK: 20000,
  BUSINESS_ERROR: 20001,
  /** 会话失效：平台前端遇到该码会清理凭证并跳登录 */
  SESSION_EXPIRED: 20081,
  LOGIN_REQUIRED: 20003,
}

/**
 * 本系统后端端点（尚未实现，保留给后端代理接管时切换）。
 * 后端给出正式路径后，只改本文件或对应的 VITE_AUTH_* 环境变量。
 */
export const AUTH_ENDPOINTS = {
  login: import.meta.env.VITE_AUTH_LOGIN_PATH || '/auth/login',
  profile: import.meta.env.VITE_AUTH_PROFILE_PATH || '/auth/me',
  logout: import.meta.env.VITE_AUTH_LOGOUT_PATH || '/auth/logout',
}

/** 课程与学习端点（同样保留给后端代理接管）。 */
export const LEARNING_ENDPOINTS = {
  courses: import.meta.env.VITE_LEARNING_COURSES_PATH || '/learning/courses',
  course: import.meta.env.VITE_LEARNING_COURSE_PATH || '/learning/courses/:courseId',
}

/**
 * 是否直连老师平台。
 * 设为 false 时改走本系统后端代理路径（后端就绪后切换，不需要改页面代码）。
 */
export const USE_PLATFORM_DIRECT = import.meta.env.VITE_PLATFORM_DIRECT !== 'false'

/**
 * 老师平台数据来源：`live`（默认，直连真实接口）| `mock`（离线演示与自动化测试）。
 *
 * 与 VITE_API_MODE 分开是有意的：
 * - VITE_API_MODE 管「本系统后端」整体 Mock；
 * - 登录与课程已经能连真实接口，不应再被 VITE_API_MODE 关掉；
 * - 测试环境固定 `mock`，保证用例不依赖外网。
 */
export const PLATFORM_DATA_MODE =
  import.meta.env.VITE_PLATFORM_MODE === 'mock' ? 'mock' : 'live'

/** 登录与课程是否走真实老师平台。 */
export const PLATFORM_LIVE = USE_PLATFORM_DIRECT && PLATFORM_DATA_MODE === 'live'

/** 端点是否仍为待确认状态（本系统后端侧），用于界面提示。 */
export const ENDPOINTS_PENDING = !USE_PLATFORM_DIRECT
