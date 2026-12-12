<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { adminApi } from '@/api'
import Pagination from '@/components/ui/Pagination.vue'
import { PERMISSION } from '@/config/roles'
import { usePermissionsStore } from '@/stores'
import { formatRelativeDay } from '@/utils/datetime'

/**
 * 会话记录列表（admin_console）。
 *
 * source 语义：`sales` 智能客服、`teaching` 智能助教。
 * 没有对应读权限的来源不渲染筛选按钮，也不发起该来源的请求
 * （前端隐藏只是体验层，真实拦截在后端）。
 */
const permissions = usePermissionsStore()

const conversations = ref([])
const source = ref('')
const page = ref(1)
const pageSize = 20
const total = ref(0)
const loading = ref(true)
const error = ref('')

const SOURCE_LABELS = {
  sales: '智能客服',
  teaching: '智能助教',
}

const sourceFilters = computed(() => {
  const filters = []
  if (permissions.can(PERMISSION.CONVERSATION_SALES_READ)) {
    filters.push({ value: 'sales', label: '智能客服' })
  }
  if (permissions.can(PERMISSION.CONVERSATION_TEACHING_READ)) {
    filters.push({ value: 'teaching', label: '智能助教' })
  }
  return filters
})

const canFilter = computed(() => sourceFilters.value.length > 1)
const hasConversations = computed(() => conversations.value.length > 0)

onMounted(() => {
  // 只有一个可见来源时直接锁定该来源，避免看到无权访问的会话。
  if (sourceFilters.value.length === 1) source.value = sourceFilters.value[0].value
  load()
})

async function load() {
  loading.value = true
  error.value = ''

  try {
    const result = await adminApi.listConversations({
      page: page.value,
      pageSize,
      source: source.value,
    })
    conversations.value = result.items
    total.value = result.total
  } catch (err) {
    error.value = err?.message || '会话加载失败，请稍后重试'
    conversations.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function changeSource(value) {
  if (source.value === value) return
  source.value = value
  page.value = 1
  load()
}

function changePage(next) {
  page.value = next
  load()
}

function sourceLabel(value) {
  return SOURCE_LABELS[value] || value || '未知来源'
}

/** 标题为空时用 id 兜底，避免列表出现空白行。 */
function titleOf(item) {
  return item.title || `会话 ${item.conversation_id}`
}
</script>

<template>
  <section class="page conversations">
    <header class="head">
      <div>
        <h1 class="head__title">会话记录</h1>
        <p class="head__desc">智能客服与智能助教的历史会话，可进入详情逐条查看问答。</p>
      </div>
      <RouterLink class="btn btn--ghost" to="/admin/leads">去客户线索</RouterLink>
    </header>

    <div v-if="canFilter" class="filters" role="group" aria-label="按来源筛选">
      <button
        type="button"
        class="chip"
        :class="{ 'is-active': source === '' }"
        :aria-pressed="source === ''"
        @click="changeSource('')"
      >
        全部
      </button>
      <button
        v-for="item in sourceFilters"
        :key="item.value"
        type="button"
        class="chip"
        :class="{ 'is-active': source === item.value }"
        :aria-pressed="source === item.value"
        @click="changeSource(item.value)"
      >
        {{ item.label }}
      </button>
    </div>

    <p v-if="loading" class="state">正在加载会话…</p>

    <div v-else-if="error" class="state state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>

    <div v-else-if="!hasConversations" class="state">
      <p>还没有会话记录。</p>
    </div>

    <template v-else>
      <ul class="rows">
        <li v-for="item in conversations" :key="item.conversation_id" class="row">
          <span class="row__dot" :class="{ 'is-teaching': item.source === 'teaching' }" />
          <div class="row__main">
            <p class="row__title">{{ titleOf(item) }}</p>
            <p class="row__meta">
              {{ sourceLabel(item.source) }} · {{ item.message_count }} 条消息 ·
              {{ formatRelativeDay(item.last_message_time) || '—' }}
            </p>
          </div>
          <RouterLink class="btn" :to="`/admin/conversations/${item.conversation_id}`">
            查看详情
          </RouterLink>
        </li>
      </ul>

      <Pagination
        v-if="total > pageSize"
        :page="page"
        :page-size="pageSize"
        :total="total"
        :disabled="loading"
        @update:page="changePage"
      />
    </template>
  </section>
</template>

<style scoped>
.conversations {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
}

.head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-4);
  flex-wrap: wrap;
}

.head__title {
  font-size: 22px;
  font-weight: 700;
}

.head__desc {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
}

.chip {
  height: 30px;
  padding: 0 var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.chip:hover {
  border-color: var(--brand-400);
  color: var(--brand-700);
}

.chip.is-active {
  border-color: var(--brand-600);
  background: var(--brand-100);
  color: var(--brand-700);
  font-weight: 500;
}

.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.row {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
}

.row__dot {
  flex: 0 0 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brand-600);
}

.row__dot.is-teaching {
  background: var(--teal-500, var(--brand-400));
}

.row__main {
  flex: 1;
  min-width: 0;
}

.row__title {
  font-size: 14px;
  font-weight: 550;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-faint);
}

.state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sp-3);
  padding: var(--sp-5);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-muted);
}

.state--error {
  color: var(--danger-600);
}

@media (max-width: 768px) {
  .row {
    flex-wrap: wrap;
  }
}
</style>
