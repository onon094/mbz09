<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { adminApi, LEAD_STATUS_LABELS } from '@/api/admin'
import Pagination from '@/components/ui/Pagination.vue'
import { PERMISSION } from '@/config/roles'
import { usePermissionsStore } from '@/stores'
import { formatRelativeDay } from '@/utils/datetime'

/**
 * 客户线索列表（admin_console）。
 *
 * - `phone_masked` 是后端脱敏值，直接展示，前端不再二次打码（否则会出现 138**** ****）；
 * - 状态筛选走服务端参数，不在前端过滤，避免分页总数与列表不一致；
 * - 「意向跟进」按钮只在有 admin:lead:follow 时出现，真实拦截仍在后端。
 */
const permissions = usePermissionsStore()

const STATUS_FILTERS = [
  { value: '', label: '全部' },
  { value: 'new', label: '新线索' },
  { value: 'contacted', label: '已联系' },
  { value: 'qualified', label: '有意向' },
  { value: 'closed', label: '已关闭' },
]

const leads = ref([])
const status = ref('')
const page = ref(1)
const pageSize = 20
const total = ref(0)
const loading = ref(true)
const error = ref('')

const canFollow = computed(() => permissions.can(PERMISSION.LEAD_WRITE))
const hasLeads = computed(() => leads.value.length > 0)

onMounted(load)

async function load() {
  loading.value = true
  error.value = ''

  try {
    const result = await adminApi.listLeads({
      page: page.value,
      pageSize,
      status: status.value,
    })
    leads.value = result.items
    total.value = result.total
  } catch (err) {
    error.value = err?.message || '线索加载失败，请稍后重试'
    leads.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function changeStatus(value) {
  if (status.value === value) return
  status.value = value
  page.value = 1
  load()
}

function changePage(next) {
  page.value = next
  load()
}

function statusLabel(value) {
  return LEAD_STATUS_LABELS[value] || value || '未知'
}

/** 从未跟进过时明确写「暂无」，不显示空白单元格。 */
function lastFollowUp(lead) {
  return lead.last_follow_up_at ? formatRelativeDay(lead.last_follow_up_at) : '暂无跟进'
}
</script>

<template>
  <section class="page leads">
    <header class="head">
      <div>
        <h1 class="head__title">客户线索</h1>
        <p class="head__desc">智能客服收集到的意向线索，手机号由后端脱敏后展示。</p>
      </div>
      <RouterLink class="btn btn--ghost" to="/admin/conversations">去会话记录</RouterLink>
    </header>

    <div class="filters" role="group" aria-label="按状态筛选">
      <button
        v-for="item in STATUS_FILTERS"
        :key="item.value || 'all'"
        type="button"
        class="chip"
        :class="{ 'is-active': status === item.value }"
        :aria-pressed="status === item.value"
        @click="changeStatus(item.value)"
      >
        {{ item.label }}
      </button>
    </div>

    <p v-if="loading" class="state">正在加载线索…</p>

    <div v-else-if="error" class="state state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>

    <div v-else-if="!hasLeads" class="state">
      <p>{{ status ? '当前筛选下没有线索。' : '还没有线索，客服对话留下联系方式后会自动出现在这里。' }}</p>
    </div>

    <template v-else>
      <ul class="rows">
        <li v-for="lead in leads" :key="lead.lead_id" class="row">
          <div class="row__main">
            <p class="row__title">
              {{ lead.name || '未留姓名' }}
              <span class="badge" :class="`badge--${lead.status}`">{{ statusLabel(lead.status) }}</span>
            </p>
            <p class="row__meta">
              {{ lead.phone_masked || '无联系方式' }} · 最后跟进 {{ lastFollowUp(lead) }}
            </p>
          </div>

          <RouterLink class="btn" :to="`/admin/leads/${lead.lead_id}`">
            {{ canFollow ? '查看并跟进' : '查看详情' }}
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
.leads {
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

.row__main {
  flex: 1;
  min-width: 0;
}

.row__title {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 14px;
  font-weight: 550;
}

.row__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-faint);
}

.badge {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 500;
  border: 1px solid var(--border);
  color: var(--text-muted);
}

.badge--new {
  border-color: var(--brand-400);
  background: var(--brand-100);
  color: var(--brand-700);
}

.badge--contacted {
  border-color: var(--info-600, #2563eb);
  color: var(--info-600, #2563eb);
}

.badge--qualified {
  border-color: var(--success-600, #15803d);
  color: var(--success-600, #15803d);
}

.badge--closed {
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
