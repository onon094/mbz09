<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import CourseCard from '@/components/learning/CourseCard.vue'
import Pagination from '@/components/ui/Pagination.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAuthStore, useLearningStore } from '@/stores'

const learning = useLearningStore()
const auth = useAuthStore()

const TABS = [
  { key: 'all', label: '全部' },
  { key: 'learning', label: '学习中' },
  { key: 'completed', label: '已完成' },
  { key: 'not_started', label: '未开始' },
]

const keyword = ref(learning.filters.keyword)
let searchTimer = null

/** 输入防抖，避免逐字符请求；切换标签立即生效。 */
watch(keyword, (value) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => learning.setKeyword(value.trim()), 300)
})

/**
 * 老师平台的课程接口不返回学习进度，此时「学习中 / 已完成」这类筛选没有数据支撑，
 * 显示出来只会让用户以为课程都还没开始。只有拿到进度数据时才展示状态筛选。
 */
const showStatusTabs = computed(() => learning.hasProgressData)

const totalLabel = computed(() => {
  if (learning.loading && !learning.loaded) return '正在读取课程…'
  return `共 ${learning.total} 门课程`
})

function countOf(key) {
  if (!learning.counts) return null
  return learning.counts[key]
}

function selectTab(key) {
  learning.setStatus(key)
}

function clearFilters() {
  keyword.value = ''
  learning.resetFilters()
}

onMounted(() => {
  learning.fetchCourses()
})

onBeforeUnmount(() => {
  clearTimeout(searchTimer)
})
</script>

<template>
  <div class="my-courses page">
    <header class="head">
      <div class="head__text">
        <h1 class="head__title">课程中心</h1>
        <p class="head__desc">
          {{ auth.isAuthenticated ? `${auth.displayName}，` : '' }}课程与视频由老师平台提供，
          这里实时读取平台上的课程数据，并接入智能助教、练习与学情能力。
        </p>
      </div>
      <div class="head__side">
        <span class="head__count">{{ totalLabel }}</span>
      </div>
    </header>

    <div class="toolbar">
      <div v-if="showStatusTabs" class="tabs" role="tablist" aria-label="按学习状态筛选">
        <button
          v-for="tab in TABS"
          :key="tab.key"
          type="button"
          role="tab"
          class="tab"
          :class="{ 'is-active': learning.filters.status === tab.key }"
          :aria-selected="learning.filters.status === tab.key"
          @click="selectTab(tab.key)"
        >
          {{ tab.label }}
          <span v-if="countOf(tab.key) !== null" class="tab__count">{{ countOf(tab.key) }}</span>
        </button>
      </div>
      <span v-else class="toolbar__hint">按课程名称或简介搜索</span>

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

    <!-- 首次进入（尚未 loaded）也要显示骨架，否则会先闪一次空态 -->
    <LoadingState
      v-if="(!learning.loaded || learning.loading) && !learning.items.length && !learning.error"
      text="正在从老师平台读取课程…"
      :rows="3"
    />

    <ErrorState
      v-else-if="learning.error"
      :error="learning.error"
      title="课程加载失败"
      description="课程数据来自老师平台，可能暂时不可达。请稍后重试；若持续失败，请检查网络与平台服务状态。"
      @retry="learning.fetchCourses({ force: true })"
    />

    <EmptyState
      v-else-if="learning.isEmpty"
      :title="learning.isFiltered ? '没有符合条件的课程' : '平台上暂时没有可显示的课程'"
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
      课程与视频内容在老师平台维护。学习进度、章节与播放能力尚需平台提供对应接口，
      接入前本页只展示课程本身信息，不显示虚构进度。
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
