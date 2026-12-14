<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import CourseCard from '@/components/learning/CourseCard.vue'
import Pagination from '@/components/ui/Pagination.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { isPlatformSessionExpired, needsLogin } from '@/api/error'
import { useAuthStore, useLearningStore } from '@/stores'

const learning = useLearningStore()
const auth = useAuthStore()

const keyword = ref(learning.filters.keyword)
let searchTimer = null

/**
 * 课程页是公开页（游客也能浏览平台课程目录），因此 401 不是「平台不可达」，
 * 而是「这条数据需要登录」。两种失败要给出不同引导，不能一句「稍后重试」了事。
 */
const isLoginError = computed(() => needsLogin(learning.error))
const isPlatformExpired = computed(() => isPlatformSessionExpired(learning.error))
const loginTarget = computed(() => ({ name: 'login', query: { redirect: '/learning', reauth: isPlatformExpired.value ? '1' : undefined } }))

const errorTitle = computed(() => (isLoginError.value ? '需要登录后查看' : '课程加载失败'))
const errorDescription = computed(() => {
  if (isPlatformExpired.value) {
    return '本站登录仍然有效，但老师平台会话已过期。重新登录老师平台账号即可恢复已授权课程和练习。'
  }
  if (isLoginError.value) {
    return '这一步需要老师平台账号登录后才能读取。登录后即可看到你已授权的课程。'
  }
  return '课程数据来自老师平台，可能暂时不可达。请稍后重试；若持续失败，请检查网络与平台服务状态。'
})

/** 输入防抖，避免逐字符请求。 */
watch(keyword, (value) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => learning.setKeyword(value.trim()), 300)
})

/**
 * 2026-12-12 收缩：「学习中 / 已完成 / 未开始」依赖学习进度，
 * 而平台不返回进度，进度本身也不在本平台范围内，因此不再提供状态筛选。
 */
const totalLabel = computed(() => {
  if (learning.loading && !learning.loaded) return '正在读取课程…'
  return `共 ${learning.total} 门课程`
})

function clearFilters() {
  keyword.value = ''
  learning.resetFilters()
}

onMounted(() => {
  learning.fetchCourses({ force: auth.isAuthenticated })
})

onBeforeUnmount(() => {
  clearTimeout(searchTimer)
})
</script>

<template>
  <div class="my-courses page">
    <header class="head">
      <div class="head__text">
        <h1 class="head__title">{{ auth.isAuthenticated ? '我的课程' : '公开课程' }}</h1>
        <p class="head__desc">
          {{ auth.isAuthenticated ? `${auth.displayName}，` : '' }}课程由老师平台维护，
          {{ auth.isAuthenticated ? '这里只展示当前账号已获授权的课程。' : '这里展示公开目录。' }}视频与进度请到老师平台查看。
        </p>
      </div>
      <div class="head__side">
        <span class="head__count">{{ totalLabel }}</span>
      </div>
    </header>

    <div class="toolbar">
      <span class="toolbar__hint">支持按课程名称或简介搜索</span>

      <div class="search">
        <label class="visually-hidden" for="course-search">搜索课程</label>
        <input
          id="course-search"
          v-model="keyword"
          type="search"
          class="search__input"
          placeholder="搜索课程名称或简介"
          autocomplete="off"
        />
      </div>
    </div>

    <!-- 游客看得到公开课程目录，但练习/助教/已授权课程需要登录，这里先把边界说清楚 -->
    <p v-if="!auth.isAuthenticated" class="guest-hint">
      <span>你正在浏览老师平台的公开课程。登录后可看到已授权的课程，并使用练习与智能助教。</span>
      <RouterLink :to="loginTarget" class="guest-hint__link">登录老师平台账号</RouterLink>
    </p>

    <!-- 首次进入（尚未 loaded）也要显示骨架，否则会先闪一次空态 -->
    <LoadingState
      v-if="(!learning.loaded || learning.loading) && !learning.items.length && !learning.error"
      text="正在从老师平台读取课程…"
      :rows="3"
    />

    <ErrorState
      v-else-if="learning.error"
      :error="learning.error"
      :title="errorTitle"
      :description="errorDescription"
      @retry="learning.fetchCourses({ force: true })"
    >
      <template #actions>
        <RouterLink v-if="isLoginError" :to="loginTarget" class="btn btn--primary">
          去登录
        </RouterLink>
        <button v-else type="button" class="btn btn--primary" @click="learning.fetchCourses({ force: true })">
          重试
        </button>
      </template>
    </ErrorState>

    <EmptyState
      v-else-if="learning.isEmpty"
      :title="learning.isFiltered ? '没有符合条件的课程' : auth.isAuthenticated ? '当前账号暂无已授权课程' : '平台上暂时没有可显示的课程'"
      :description="
        learning.isFiltered
          ? '换个关键词后再试。'
          : '课程由老师平台发布与维护，开通新课程后重新进入本页即可看到。'
      "
    >
      <button v-if="learning.isFiltered" type="button" class="btn" @click="clearFilters">
        清除筛选
      </button>
      <button v-else type="button" class="btn" @click="learning.fetchCourses({ force: true })">
        重新加载
      </button>
    </EmptyState>

    <div v-else class="grid">
      <CourseCard v-for="course in learning.items" :key="course.id" :course="course" />
    </div>

    <Pagination
      v-if="learning.hasMorePages && !learning.loading && !learning.error"
      class="pager"
      :page="learning.page"
      :page-size="learning.pageSize"
      :total="learning.total"
      @update:page="learning.setPage"
    />

    <p v-if="!learning.loading && !learning.error && learning.items.length" class="footnote">
      本平台不做课程管理：章节、视频、学习进度由老师平台提供，这里只展示课程本身的信息。
    </p>
  </div>
</template>

<style scoped>
.my-courses {
  padding-top: var(--sp-6);
  padding-bottom: var(--sp-7);
}

.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sp-4);
  flex-wrap: wrap;
}

.head__title {
  font-size: 24px;
  font-weight: 680;
  letter-spacing: -0.01em;
}

.head__desc {
  margin-top: var(--sp-1);
  font-size: 13px;
  color: var(--text-muted);
  max-width: 68ch;
  line-height: 1.7;
}

.head__side {
  padding-top: 6px;
}

.head__count {
  font-size: 12px;
  color: var(--text-faint);
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-3);
  margin: var(--sp-5) 0 var(--sp-4);
  flex-wrap: wrap;
}

.tabs {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  padding: 3px;
  background: var(--surface-3);
  border-radius: var(--radius-sm);
}

.tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 var(--sp-3);
  border: none;
  border-radius: 6px;
  background: transparent;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.tab:hover {
  color: var(--text);
}

.tab.is-active {
  background: var(--surface);
  color: var(--brand-700);
  font-weight: 550;
  box-shadow: var(--shadow-sm);
}

.tab__count {
  font-size: 11px;
  color: var(--text-faint);
}

.tab.is-active .tab__count {
  color: var(--brand-600);
}

.search__input {
  width: 240px;
  height: 34px;
  padding: 0 var(--sp-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 13px;
  color: var(--text);
}

.toolbar__hint {
  font-size: 12px;
  color: var(--text-faint);
}

.pager {
  margin-top: var(--sp-5);
  border-top: 1px solid var(--border);
}

.guest-hint {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-3);
  flex-wrap: wrap;
  margin-bottom: var(--sp-4);
  padding: var(--sp-3) var(--sp-4);
  background: var(--brand-50);
  border: 1px solid var(--brand-100);
  border-radius: var(--radius);
  font-size: 13px;
  color: var(--text-muted);
}

.guest-hint__link {
  flex: 0 0 auto;
  font-size: 13px;
  font-weight: 550;
  color: var(--brand-700);
}

.guest-hint__link:hover {
  text-decoration: underline;
}

.search__input::placeholder {
  color: var(--text-faint);
}

.search__input:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(255px, 1fr));
  gap: var(--sp-4);
}

.footnote {
  margin-top: var(--sp-5);
  font-size: 12px;
  color: var(--text-faint);
}

@media (max-width: 768px) {
  .my-courses {
    padding-top: var(--sp-5);
  }

  .head__title {
    font-size: 20px;
  }

  .toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .tabs {
    overflow-x: auto;
    scrollbar-width: none;
  }

  .tabs::-webkit-scrollbar {
    display: none;
  }

  .tab {
    white-space: nowrap;
  }

  .search__input {
    width: 100%;
  }

  .grid {
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: var(--sp-3);
  }
}
</style>
