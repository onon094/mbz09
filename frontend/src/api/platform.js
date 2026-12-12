/**
 * 老师平台业务接口（登录 / 用户信息 / 课程列表）。
 *
 * 只做三件事：调端点、把平台原始字段映射成前端模型、把异常交给 platformClient 归一。
 * 字段名一律以实测响应为准（见下方每个 adapt 函数的注释），不做无依据猜测。
 */
import { PLATFORM_ENDPOINTS } from '@/config/endpoints'
import { pickCourseTheme } from '@/utils/theme'

import platformClient from './platformClient'

/**
 * 平台用户信息归一。
 *
 * 实测：未登录时 `getMemberInfo` 返回 `{ code: 20000, data: { userInfo: null } }`，
 * 已登录时 userInfo 为对象。平台前端只用到昵称、手机号、头像三类字段，
 * 但压缩代码里取不到确切键名，因此这里按常见命名做兼容取值，
 * 全部缺失时退化为手机号/「学员」，不影响页面渲染。
 */
export function adaptMember(raw, fallback = {}) {
  if (!raw || typeof raw !== 'object') return null

  const nickname =
    raw.nickname ?? raw.nickName ?? raw.name ?? raw.username ?? raw.userName ?? ''
  const mobile = raw.mobile ?? raw.phone ?? raw.mobilePhone ?? ''
  const avatar = raw.avatar ?? raw.avatarUrl ?? raw.headImg ?? raw.headImgUrl ?? ''

  return {
    // 平台用户 ID 是后续后端建立 external_user_id 映射的依据，保持字符串不转数字。
    externalId: raw.id != null ? String(raw.id) : fallback.externalId || '',
    nickname: String(nickname || mobile || '学员'),
    mobile: String(mobile || fallback.mobile || ''),
    avatar: String(avatar || ''),
    raw,
  }
}

/**
 * 课程归一。
 *
 * 实测列表项字段：
 * id, title, cover, description(HTML), duration(秒，浮点), lessonNum(讲次),
 * subjectId, subjectParentId, teacherId, price, buyCount, viewCount,
 * status("Normal"), gmtCreate, gmtModified
 *
 * 注意：列表接口不返回章节、视频、学习进度，因此这里不伪造进度字段。
 */
export function adaptPlatformCourse(raw) {
  if (!raw || typeof raw !== 'object') return null

  return {
    id: raw.id != null ? String(raw.id) : null,
    title: raw.title || raw.name || '未命名课程',
    cover: raw.cover || raw.coverUrl || '',
    // 平台不返回主题色：用 subjectId 稳定散列，同一模块的课程颜色一致，
    // 缺封面时也不会 38 张卡长得一模一样。
    theme: pickCourseTheme(raw.subjectId ?? raw.id),
    // description 是富文本 HTML，界面只做纯文本摘要，绝不 v-html 直接插入。
    descriptionHtml: raw.description || '',
    intro: stripHtml(raw.description || ''),
    durationSeconds: Number.isFinite(Number(raw.duration)) ? Number(raw.duration) : 0,
    lessonCount: Number.isFinite(Number(raw.lessonNum)) ? Number(raw.lessonNum) : 0,
    subjectId: raw.subjectId != null ? String(raw.subjectId) : '',
    subjectParentId: raw.subjectParentId != null ? String(raw.subjectParentId) : '',
    price: Number(raw.price) || 0,
    viewCount: Number(raw.viewCount) || 0,
    created_at: raw.gmtCreate || null,
    updated_at: raw.gmtModified || null,
  }
}

/**
 * 课程视频归一。
 *
 * 契约来源：practice 模块交付的前端开发文档 §5.3（字段名由后端联调确认）。
 * 平台原始字段 → 前端统一 snake_case：
 * videoSourceId → video_id, chapterId → chapter_id, duration → duration_seconds,
 * courseDocument → course_document, summary → summary。
 *
 * 只保留练习/考试出题需要的字段；视频播放地址、封面不进前端模型（本平台不做播放）。
 */
export function adaptPlatformVideo(raw) {
  if (!raw || typeof raw !== 'object') return null

  const videoId = raw.videoSourceId ?? raw.video_id ?? raw.videoId ?? ''
  if (!videoId) return null

  return {
    video_id: String(videoId),
    chapter_id: raw.chapterId != null ? String(raw.chapterId) : null,
    title: String(raw.title ?? raw.name ?? ''),
    duration_seconds: Number(raw.duration ?? raw.duration_seconds ?? 0) || 0,
    course_document: String(raw.courseDocument ?? raw.course_document ?? ''),
    summary: String(raw.summary ?? ''),
  }
}

/** 视频列表归一：兼容 { items } / { list } 两种容器。 */
export function adaptPlatformVideoList(data) {
  const container = data?.data && !Array.isArray(data.data) ? data.data : data || {}
  const rawItems = container.items || container.list || []
  const items = (Array.isArray(rawItems) ? rawItems : []).map(adaptPlatformVideo).filter(Boolean)

  return {
    items,
    total: Number(container.total) || items.length,
  }
}

/** 课程分页归一：平台返回 { current, total, pages, size, hasPrevious, hasNext, items }。 */
export function adaptPlatformCoursePage(data) {
  const items = Array.isArray(data?.items)
    ? data.items.map(adaptPlatformCourse).filter(Boolean)
    : []

  return {
    items,
    page: Number(data?.current) || 1,
    pageSize: Number(data?.size) || items.length,
    total: Number(data?.total) || items.length,
    pages: Number(data?.pages) || 1,
    hasNext: Boolean(data?.hasNext),
  }
}

/**
 * 去掉富文本标签，产出单行纯文本摘要。
 * 用 DOMParser 而不是正则，避免标签嵌套与实体转义处理不全。
 */
export function stripHtml(html) {
  if (!html) return ''
  try {
    const doc = new DOMParser().parseFromString(String(html), 'text/html')
    return (doc.body.textContent || '').replace(/\s+/g, ' ').trim()
  } catch {
    return String(html).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim()
  }
}

export const platformApi = {
  /**
   * 用老师平台账号登录。
   * 实测：POST body `{ mobile, password }`；成功返回 `data.token`。
   * @returns {Promise<{token: string}>}
   */
  async login({ mobile, password }) {
    const data = await platformClient.post(PLATFORM_ENDPOINTS.login, { mobile, password })
    const token = data?.token || ''
    if (!token) {
      throw Object.assign(new Error('登录成功但未返回凭证，请联系平台管理员'), {
        code: 'PLATFORM_NO_TOKEN',
        status: 200,
        __normalized: true,
      })
    }
    return { token }
  },

  /**
   * 当前登录用户。
   * @returns {Promise<null | {externalId, nickname, mobile, avatar}>} 未登录返回 null
   */
  async member({ mobile } = {}) {
    const data = await platformClient.get(PLATFORM_ENDPOINTS.memberInfo)
    return adaptMember(data?.userInfo, { mobile })
  },

  /**
   * 分页课程列表。
   * @param {{page?: number, size?: number, subjectId?: string|number|null}} query
   */
  async coursePage({ page = 1, size = 12, subjectId = null } = {}) {
    const data = await platformClient.post(
      PLATFORM_ENDPOINTS.courseList(page, size, subjectId),
      {},
    )
    return adaptPlatformCoursePage(data)
  },

  /**
   * 我的课程（已授权）。练习/考试选课用这个，而不是公开课程列表：
   * 公开列表包含所有在售课程，我的课程才代表学员可出题的范围。
   */
  async myCourses({ page = 1, size = 100 } = {}) {
    const data = await platformClient.post(PLATFORM_ENDPOINTS.myCourses(page, size), {})
    return adaptPlatformCoursePage(data)
  },

  /** 课程视频列表（章节 / 时长 / 正文 / 摘要）。 */
  async courseVideos(courseId, { page = 1, size = 100 } = {}) {
    if (!courseId) {
      throw Object.assign(new Error('缺少课程 ID'), {
        code: 'VALIDATION_ERROR',
        status: 422,
        __normalized: true,
      })
    }
    const data = await platformClient.post(
      PLATFORM_ENDPOINTS.videoList(courseId, page, size),
      {},
    )
    return adaptPlatformVideoList(data)
  },
}

export default platformApi
