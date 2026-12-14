import { defineStore } from 'pinia'

import { authStorage } from '@/api/authStorage'
import { COURSE_STATUS, learningApi } from '@/api'

/**
 * 课程与学习进度的前端状态。
 *
 * 数据来源是老师平台（经本系统后端代理），本 store 只做缓存与筛选，
 * 不持有任何伪造的课程或进度。
 *
 * 竞态保护：连续切换筛选时，用 requestSeq 丢弃过期响应，
 * 避免慢请求覆盖快请求的结果。
 */
export const useLearningStore = defineStore('learning', {
  state: () => ({
    items: [],
    total: 0,
    pages: 1,
    counts: null,
    page: 1,
    pageSize: 12,
    loading: false,
    error: null,
    loaded: false,
    requestSeq: 0,
    filters: {
      status: 'all',
      keyword: '',
    },
  }),

  getters: {
    /** 正在学习的课程，用于首页「继续学习」。 */
    continueCourse: (state) =>
      state.items.find((course) => course.status === COURSE_STATUS.LEARNING) || null,

    isEmpty: (state) => !state.loading && !state.error && state.items.length === 0,

    /** 是否处于筛选状态（用于空态文案区分「没有课程」与「筛选无结果」）。 */
    isFiltered: (state) => state.filters.status !== 'all' || Boolean(state.filters.keyword.trim()),

    /**
     * 当前数据是否带学习进度。
     * 老师平台课程接口不返回进度，此时界面隐藏「学习中/已完成」筛选与进度条，
     * 只展示课程本身信息，避免出现一屏「未开始」的假状态。
     */
    hasProgressData: (state) => state.items.some((course) => course.hasProgress),

    /** 是否需要分页（只有真实平台数据会有多页）。 */
    hasMorePages: (state) => state.pages > 1,
  },

  actions: {
    /**
     * 拉取我的课程。
     * @param {{force?: boolean}} options force=true 时忽略已有缓存
     */
    async fetchCourses({ force = false } = {}) {
      if (this.loading) return
      if (this.loaded && !force && !this.isFiltered) return

      const seq = ++this.requestSeq
      this.loading = true
      this.error = null

      try {
        const result = await learningApi.listCourses({
          authorized: Boolean(authStorage.getToken()),
          status: this.filters.status,
          keyword: this.filters.keyword,
          page: this.page,
          pageSize: this.pageSize,
        })
        if (seq !== this.requestSeq) return

        this.items = result.items
        this.total = result.total
        this.pages = result.pages || 1
        this.counts = result.counts
        this.loaded = true
      } catch (error) {
        if (seq !== this.requestSeq) return
        this.loaded = false
        this.error = error
        this.items = []
        this.total = 0
        this.pages = 1
      } finally {
        if (seq === this.requestSeq) this.loading = false
      }
    },

    setStatus(status) {
      if (this.filters.status === status) return Promise.resolve()
      this.filters.status = status
      this.page = 1
      return this.fetchCourses({ force: true })
    },

    /** 翻页（平台数据分页在服务端完成）。 */
    setPage(page) {
      const next = Math.max(1, Number(page) || 1)
      if (this.page === next) return Promise.resolve()
      this.page = next
      return this.fetchCourses({ force: true })
    },

    setKeyword(keyword) {
      const value = String(keyword || '')
      if (this.filters.keyword === value) return Promise.resolve()
      this.filters.keyword = value
      this.page = 1
      return this.fetchCourses({ force: true })
    },

    resetFilters() {
      this.filters.status = 'all'
      this.filters.keyword = ''
      this.page = 1
      return this.fetchCourses({ force: true })
    },

    /** 登出时清理，避免下一个账号看到上一个账号的课程。 */
    reset() {
      this.requestSeq += 1
      this.items = []
      this.total = 0
      this.pages = 1
      this.counts = null
      this.loading = false
      this.error = null
      this.loaded = false
      this.page = 1
      this.filters = { status: 'all', keyword: '' }
    },
  },
})
