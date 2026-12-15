<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { auditApi } from '@/api'
import { cleanParams, errorMessage, formatTime, prettyJson, toUtcIso } from '@/utils/format'

const TARGET_TYPE_OPTIONS = [
  { value: 'sys_user', label: '用户' },
  { value: 'sys_role', label: '角色' },
  { value: 'permission', label: '权限码' },
  { value: 'crm_lead', label: '线索' },
  { value: 'admin_config', label: '运行配置' },
  { value: 'sales_faq', label: 'FAQ' },
  { value: 'knowledge_document', label: '课件知识文档' },
]
const TARGET_TYPE_LABELS = TARGET_TYPE_OPTIONS.reduce((labels, option) => {
  labels[option.value] = option.label
  return labels
}, {})

// 日期时间范围选择器绑定本地时间 Date，提交前用 toUtcIso 转成 UTC ISO 串
const defaultTime = [
  new Date(2000, 1, 1, 0, 0, 0),
  new Date(2000, 1, 1, 23, 59, 59),
]

const filters = reactive({
  operatorId: '',
  action: '',
  targetType: '',
  dateRange: null,
})
const logs = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const actions = ref([])
const actionsLoading = ref(false)

function targetTypeLabel(type) {
  return TARGET_TYPE_LABELS[type] || type || '—'
}

function actionTagType(action) {
  const value = String(action || '')
  if (value.includes('delete')) return 'danger'
  if (
    value.includes('create') ||
    value.includes('upload') ||
    value.includes('rebuild') ||
    value.includes('follow')
  ) {
    return 'success'
  }
  if (
    value.includes('update') ||
    value.includes('replace') ||
    value.includes('reset') ||
    value.includes('status')
  ) {
    return 'warning'
  }
  return 'info'
}

function hasChange(row) {
  return (
    (row.before !== null && row.before !== undefined) ||
    (row.after !== null && row.after !== undefined)
  )
}

function changeBlocks(row) {
  return [
    { label: '变更前 before', content: prettyJson(row.before) },
    { label: '变更后 after', content: prettyJson(row.after) },
  ]
}

async function loadActions() {
  actionsLoading.value = true
  try {
    const list = await auditApi.actions()
    actions.value = Array.isArray(list) ? list : []
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载审计动作列表失败'))
  } finally {
    actionsLoading.value = false
  }
}

async function loadLogs() {
  loading.value = true
  try {
    const data = await auditApi.list(
      cleanParams({
        operator_id: filters.operatorId.trim(),
        action: filters.action,
        target_type: filters.targetType,
        date_from: toUtcIso(filters.dateRange?.[0]),
        date_to: toUtcIso(filters.dateRange?.[1]),
        page: page.value,
        page_size: pageSize.value,
      }),
    )
    logs.value = Array.isArray(data?.items) ? data.items : []
    total.value = Number(data?.total) || 0
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载审计日志失败'))
  } finally {
    loading.value = false
  }
}

function handleQuery() {
  page.value = 1
  loadLogs()
}

function handleReset() {
  filters.operatorId = ''
  filters.action = ''
  filters.targetType = ''
  filters.dateRange = null
  page.value = 1
  loadLogs()
}

function handleRefresh() {
  loadLogs()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadLogs()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadLogs()
}

onMounted(() => {
  loadLogs()
  loadActions()
})
</script>

<template>
  <section class="page">
    <div class="page-head">
      <div>
        <h2>审计日志</h2>
        <p>记录后台写操作的操作人、动作、对象以及变更前后的数据。</p>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="filters.operatorId"
          class="filter-item"
          placeholder="操作人 user_id"
          clearable
          @keyup.enter="handleQuery"
        />
        <el-select
          v-model="filters.action"
          class="filter-item"
          placeholder="全部动作"
          clearable
          filterable
          :loading="actionsLoading"
        >
          <el-option
            v-for="action in actions"
            :key="action"
            :label="action"
            :value="action"
          />
        </el-select>
        <el-select
          v-model="filters.targetType"
          class="filter-item"
          placeholder="全部对象类型"
          clearable
        >
          <el-option
            v-for="option in TARGET_TYPE_OPTIONS"
            :key="option.value"
            :label="option.label + '（' + option.value + '）'"
            :value="option.value"
          />
        </el-select>
        <el-date-picker
          v-model="filters.dateRange"
          class="filter-item date-range"
          type="datetimerange"
          :default-time="defaultTime"
          range-separator="至"
          start-placeholder="开始时间"
          end-placeholder="结束时间"
          unlink-panels
        />
        <el-button type="primary" @click="handleQuery">
          <el-icon><Search /></el-icon>
          <span>查询</span>
        </el-button>
        <el-button @click="handleReset">重置</el-button>
        <el-button @click="handleRefresh">
          <el-icon><Refresh /></el-icon>
          <span>刷新</span>
        </el-button>
      </div>
      <div class="hint" style="margin-top: 10px">
        筛选时间按本地时区输入，查询时会转换为 UTC 提交；变更列可查看操作前后的 JSON。
      </div>

      <el-table
        v-loading="loading"
        :data="logs"
        row-key="audit_id"
        empty-text="暂无审计日志"
        style="margin-top: 14px"
      >
        <el-table-column label="时间" width="180">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作人" min-width="150">
          <template #default="{ row }">
            <div>{{ row.operator_name || row.operator_id }}</div>
            <div v-if="row.operator_name" class="mono small muted">
              {{ row.operator_id }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="动作" min-width="180">
          <template #default="{ row }">
            <el-tag :type="actionTagType(row.action)" size="small" effect="plain">
              {{ row.action }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="对象" min-width="220">
          <template #default="{ row }">
            <div class="object-cell">
              <el-tag size="small" effect="plain">{{ targetTypeLabel(row.target_type) }}</el-tag>
              <span class="mono small muted">
                {{ row.target_type }} / {{ row.target_id }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="变更" width="110" align="center">
          <template #default="{ row }">
            <el-popover
              v-if="hasChange(row)"
              placement="left"
              :width="460"
              trigger="click"
            >
              <template #reference>
                <el-button link type="primary" size="small">查看变更</el-button>
              </template>
              <div class="change-panel">
                <div
                  v-for="block in changeBlocks(row)"
                  :key="block.label"
                  class="change-block"
                >
                  <div class="change-title">{{ block.label }}</div>
                  <pre class="json-box">{{ block.content }}</pre>
                </div>
              </div>
            </el-popover>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-row">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </section>
</template>

<style scoped>
.object-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.change-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.change-title {
  margin-bottom: 4px;
  color: var(--muted);
  font-size: 12px;
}

.json-box {
  margin: 0;
  padding: 10px 12px;
  max-height: 240px;
  overflow: auto;
  border-radius: 8px;
  background: var(--panel-3);
  color: var(--text-2);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
