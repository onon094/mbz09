import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { courseSource, learningApi, request } from '@/api'
import { useAuthStore, useLearningStore } from '@/stores'

import { COURSE_STATUS, adaptCourse, adaptCourseList } from '@/api/learning'

vi.mock('@/mocks', async (load) => ({ ...(await load()), isMockEnabled: () => false }))

/** 后端风格的一条原始课程（snake_case，模拟原平台经代理后的返回）。 */
function rawCourse(overrides = {}) {
  return {
    course_id: 'c-1',
    title: '示例课程',
    teacher_name: '张老师',
    intro: '简介',
    theme: 'teal',
    chapter_count: 2,
    video_count: 4,
    completed_video_count: 1,
    progress_percent: 25,
    last_video_id: 'v-2',
    last_video_title: '1-2',
    last_studied_at: '2026-12-10T13:20:00Z',
    status: 'learning',
    ...overrides,
  }
}

describe('课程字段归一', () => {
  it('把后端 snake_case 转为前端模型', () => {
    const course = adaptCourse(rawCourse())

    expect(course).toMatchObject({
      id: 'c-1',
      title: '示例课程',
      teacher: '张老师',
      theme: 'teal',
      chapterCount: 2,
      videoCount: 4,
      completedVideoCount: 1,
      progressPercent: 25,
      lastVideoId: 'v-2',
      status: COURSE_STATUS.LEARNING,
    })
  })

  it('兼容 camelCase 与常见别名', () => {
    const course = adaptCourse({
      courseId: 'c-2',
      name: '别名课程',
      teacherName: '李老师',
      description: '描述字段',
      chapterCount: 3,
      videoCount: 9,
      progressPercent: 60,
      lastVideoId: 'v-9',
      status: 'learning',
    })

    expect(course.id).toBe('c-2')
    expect(course.title).toBe('别名课程')
    expect(course.teacher).toBe('李老师')
    expect(course.intro).toBe('描述字段')
    expect(course.chapterCount).toBe(3)
    expect(course.progressPercent).toBe(60)
  })

  it('缺少 status 时按进度推断，避免出现无法渲染的状态', () => {
    expect(adaptCourse(rawCourse({ status: undefined, progress_percent: 100 })).status).toBe(
      COURSE_STATUS.COMPLETED,
    )
    expect(adaptCourse(rawCourse({ status: undefined, progress_percent: 30 })).status).toBe(
      COURSE_STATUS.LEARNING,
    )
    expect(adaptCourse(rawCourse({ status: undefined, progress_percent: 0 })).status).toBe(
      COURSE_STATUS.NOT_STARTED,
    )
  })

  it('未知状态值按进度推断，不把非法值直接当作有效状态', () => {
    // 有进度说明在学习，低于 100 归为 learning
    expect(adaptCourse(rawCourse({ status: 'paused', progress_percent: 25 })).status).toBe(
      COURSE_STATUS.LEARNING,
    )
    // 无进度且状态未知，只能视为未开始
    expect(adaptCourse(rawCourse({ status: 'paused', progress_percent: 0 })).status).toBe(
      COURSE_STATUS.NOT_STARTED,
    )
  })

  it('进度百分比被限制在 0-100 且取整', () => {
    expect(adaptCourse(rawCourse({ progress_percent: 128 })).progressPercent).toBe(100)
    expect(adaptCourse(rawCourse({ progress_percent: -5 })).progressPercent).toBe(0)
    expect(adaptCourse(rawCourse({ progress_percent: 33.6 })).progressPercent).toBe(34)
  })

  it('缺字段时给出安全默认值，不产生 undefined 渲染', () => {
    const course = adaptCourse({})

    expect(course.title).toBe('未命名课程')
    expect(course.teacher).toBe('')
    expect(course.chapters).toEqual([])
    expect(course.theme).toBe('indigo')
    // 没有进度字段时必须是 null（表示「平台未提供进度」），不能伪造成 0%。
    expect(course.progressPercent).toBeNull()
    expect(course.hasProgress).toBe(false)
  })

  it('老师平台原始课程：富文本简介转纯文本，保留封面与讲次时长', () => {
    const course = adaptCourse({
      id: '1947866074820304898',
      title: '第五模块: Transformer热身赛',
      cover: 'https://example.com/cover.jpg',
      description: '<p>本模块是 <strong>Transformer</strong> 的入门内容。</p>',
      duration: 5293.0,
      lessonNum: 8,
    })

    // HTML 必须被剥成纯文本，避免组件直接渲染标签
    expect(course.intro).toBe('本模块是 Transformer 的入门内容。')
    expect(course.intro).not.toContain('<')
    expect(course.cover).toBe('https://example.com/cover.jpg')
    expect(course.lessonCount).toBe(8)
    expect(course.durationSeconds).toBe(5293)
    // 平台不返回进度：不得冒充「未开始」
    expect(course.progressPercent).toBeNull()
    expect(course.hasProgress).toBe(false)
    expect(course.chapters).toEqual([])
  })

  it('非对象输入返回 null，由调用方决定空态', () => {
    expect(adaptCourse(null)).toBeNull()
    expect(adaptCourse(undefined)).toBeNull()
    expect(adaptCourse('x')).toBeNull()
  })

  it('章节与视频明细归一，并过滤脏数据', () => {
    const course = adaptCourse(
      rawCourse({
        chapters: [
          {
            chapter_id: 'ch-1',
            title: '第 1 章',
            videos: [
              { video_id: 'v-1', title: '1-1', duration_seconds: 600, completed: true },
              { videoId: 'v-2', name: '1-2', durationSeconds: 90, finished: false },
              null,
            ],
          },
          null,
        ],
      }),
    )

    expect(course.chapters).toHaveLength(1)
    expect(course.chapters[0].id).toBe('ch-1')
    expect(course.chapters[0].videos).toHaveLength(2)
    expect(course.chapters[0].videos[0]).toEqual({
      id: 'v-1',
      title: '1-1',
      durationSeconds: 600,
      completed: true,
    })
    expect(course.chapters[0].videos[1]).toEqual({
      id: 'v-2',
      title: '1-2',
      durationSeconds: 90,
      completed: false,
    })
  })

  it('没有章节时章节数回退为 0', () => {
    const course = adaptCourse(rawCourse({ chapter_count: undefined, chapters: [] }))
    expect(course.chapterCount).toBe(0)
  })
})

describe('分页响应归一', () => {
  it('解包 {items,page,page_size,total}', () => {
    const result = adaptCourseList({
      items: [rawCourse()],
      page: 2,
      page_size: 10,
      total: 31,
    })

    expect(result.items).toHaveLength(1)
    expect(result.items[0].id).toBe('c-1')
    expect(result.page).toBe(2)
    expect(result.pageSize).toBe(10)
    expect(result.total).toBe(31)
  })

  it('兼容 data 包裹与 list 装载字段', () => {
    const result = adaptCourseList({ data: { list: [rawCourse()], total: 1 } })

    expect(result.items).toHaveLength(1)
    expect(result.total).toBe(1)
  })

  it('缺少 counts 时返回 null，界面退化为不带数字的筛选标签', () => {
    expect(adaptCourseList({ items: [] }).counts).toBeNull()
    expect(adaptCourseList({ items: [], counts: { all: 3 } }).counts).toEqual({ all: 3 })
  })

  it('空响应返回空列表而不是抛错', () => {
    expect(adaptCourseList({}).items).toEqual([])
    expect(adaptCourseList(null).items).toEqual([])
  })
})

describe('平台课程授权隔离', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
  })

  function login(id) {
    useAuthStore().setSession({ user: { userId: id }, token: 'session-' + id })
  }

  it('游客看公开目录，登录和换号必须重取授权，过时响应不能覆盖新账号', async () => {
    const store = useLearningStore()
    const get = vi.spyOn(request, 'get').mockResolvedValueOnce({ items: [{ id: 'public' }] })
    await store.fetchCourses()
    expect(get.mock.calls[0][0]).toBe('/learning/catalog')
    expect(store.items[0].id).toBe('public')
    login('A')
    expect(store.items).toEqual([])
    let finish
    get.mockReturnValueOnce(new Promise((resolve) => { finish = resolve }))
    const slow = store.fetchCourses()
    login('B')
    get.mockResolvedValueOnce({ items: [{ id: 'B' }] })
    await store.fetchCourses()
    finish({ items: [{ id: 'A' }] })
    await slow
    expect(get.mock.calls.slice(1).map(([url]) => url)).toEqual(['/learning/courses', '/learning/courses'])
    expect(store.items.map(({ id }) => id)).toEqual(['B'])
    useAuthStore().handleUnauthorized()
    expect(store.items).toEqual([])
  })

  it('练习与考试不混入知识库，空列表和平台过期是两种结果', async () => {
    const get = vi.spyOn(request, 'get').mockResolvedValueOnce({ items: [] })
    expect(await courseSource.myCourses()).toEqual([])
    expect(get).toHaveBeenCalledTimes(1)
    const expired = { code: 'PLATFORM_SESSION_EXPIRED', status: 401 }
    get.mockRejectedValueOnce(expired)
    await expect(courseSource.myCourses()).rejects.toEqual(expired)
  })

  it('练习和登录后的详情可以读取第二页，未授权课程不能从公开目录补齐', async () => {
    login('A')
    const get = vi.spyOn(request, 'get').mockImplementation(async (path, config) => {
      expect(path).toBe('/learning/courses')
      return { items: [{ id: String(config.params.page) }], pages: 2 }
    })
    expect((await courseSource.myCourses()).map(({ id }) => id)).toEqual(['1', '2'])
    expect((await learningApi.getCourse('2', { authorized: true })).id).toBe('2')
    await expect(learningApi.getCourse('public', { authorized: true })).rejects.toMatchObject({ code: 'NOT_FOUND' })
    expect(get).toHaveBeenCalledTimes(6)
  })
})
