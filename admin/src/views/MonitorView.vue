<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { monitorApi } from '@/api'
import { errorMessage, formatTime } from '@/utils/format'

const REFRESH_INTERVAL_MS = 20 * 1000
const TOKEN_USAGE_DAYS = 7

const TASK_STATUS = {
  pending: { label: '待处理', type: 'info' },
  indexing: { label: '构建中', type: 'warning' },
  ready: { label: '就绪', type: 'success' },
  failed: { label: '失败', type: 'danger' },
}

const autoRefresh = ref(true)
const refreshing = ref(false)

const health = ref(null)
const healthLoading = ref(false)
const healthError = ref('')

const kbTasks = ref(null)
const kbLoading = ref(false)
const kbError = ref('')

const tokenUsage = ref(null)
const usageLoading = ref(false)
const usageError = ref('')

let refreshTimer = null

const taskRows = computed(() => kbTasks.value?.tasks || [])
const usageRows = computed(() => tokenUsage.value?.data || [])

function taskStatusLabel(status) {
  return TASK_STATUS[status]?.label || status || '—'
}

function taskStatusType(status) {
  return TASK_STATUS[status]?.type || 'info'
}

// 三个接口各自维护 loading / error，互不影响；返回错误对象供 loadAll 统一提示
async function loadHealth() {
  healthLoading.value = true
  healthError.value = ''
  try {
    health.value = await monitorApi.health()
    return null
  } catch (error) {
    healthError.value = errorMessage(error, '健康检查加载失败')
    return error
  } finally {
    healthLoading.value = false
  }
}

async function loadKbTasks() {
  kbLoading.value = true
  kbError.value = ''
  try {
    kbTasks.value = await monitorApi.kbTasks()
    return null
  } catch (error) {
    kbError.value = errorMessage(error, '知识库任务加载失败')
    return error
  } finally {
    kbLoading.value = false
  }
}

async function loadTokenUsage() {
  usageLoading.value = true
  usageError.value = ''
  try {
    tokenUsage.value = await monitorApi.tokenUsage(TOKEN_USAGE_DAYS)
    return null
  } catch (error) {
    usageError.value = errorMessage(error, 'Token 用量加载失败')
    return error
  } finally {
    usageLoading.value = false
  }
}

async function loadAll({ notify = true } = {}) {
  refreshing.value = true
  try {
    const results = await Promise.all([loadHealth(), loadKbTasks(), loadTokenUsage()])
    if (notify) {
      const firstError = results.find(Boolean)
      if (firstError) ElMessage.error(errorMessage(firstError, '监控数据加载失败'))
    }
  } finally {
    refreshing.value = false
  }
}

function stopTimer() {
  if (refreshTimer) {
    window.clearInterval(refreshTimer)
    refreshTimer = null
  }
}

function startTimer() {
  stopTimer()
  refreshTimer = window.setInterval(() => {
    if (autoRefresh.value) loadAll({ notify: false })
  }, REFRESH_INTERVAL_MS)
}

watch(autoRefresh, (enabled) => {
  if (enabled) startTimer()
  else stopTimer()
})

onMounted(() => {
  loadAll()
  startTimer()
})

onBeforeUnmount(stopTimer)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h2>系统监控</h2>
        <p>健康检查、知识库构建任务与近 {{ TOKEN_USAGE_DAYS }} 天 token 用量；异常仅展示，不自动告警。</p>
      </div>
      <div class="toolbar">
        <el-switch v-model="autoRefresh" active-text="每 20 秒自动刷新" />
        <el-button :loading="refreshing" @click="loadAll()">
          <el-icon><Refresh /></el-icon>
          立即刷新
        </el-button>
      </div>
    </div>

    <div v-loading="healthLoading" class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">健康检查</h3>
          <p class="card-subtitle">探针只做展示，不自动告警</p>
        </div>
        <el-tag
          v-if="health && !healthError"
          :type="health.all_ok ? 'success' : 'danger'"
        >
          {{ health.all_ok ? '全部正常' : '存在异常' }}
        </el-tag>
      </div>
      <div v-if="healthError" class="empty-state">健康检查加载失败：{{ healthError }}</div>
      <el-table v-else-if="health" :data="health.checks || []" empty-text="暂无检查项">
        <el-table-column prop="name" label="检查项" min-width="150" />
        <el-table-column label="结果" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.ok ? 'success' : 'danger'">
              {{ row.ok ? '正常' : '异常' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="详情" min-width="260">
          <template #default="{ row }">{{ row.detail || '—' }}</template>
        </el-table-column>
        <el-table-column label="耗时（ms）" width="110" align="right">
          <template #default="{ row }">
            {{ row.latency_ms === null || row.latency_ms === undefined ? '—' : row.latency_ms }}
          </template>
        </el-table-column>
        <el-table-column label="检查时间" width="200">
          <template #default>{{ formatTime(health.checked_at) }}</template>
        </el-table-column>
      </el-table>
      <div v-else class="empty-state">暂无健康检查数据</div>
    </div>

    <div v-loading="kbLoading" class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">知识库构建任务</h3>
          <p class="card-subtitle">数据来自助教知识库状态</p>
        </div>
        <el-tag
          v-if="kbTasks && !kbError && kbTasks.source_available"
          :type="kbTasks.is_rebuilding ? 'warning' : 'success'"
        >
          {{ kbTasks.is_rebuilding ? '构建中' : '空闲' }}
        </el-tag>
      </div>
      <div v-if="kbError" class="empty-state">知识库任务加载失败：{{ kbError }}</div>
      <div v-else-if="!kbTasks" class="empty-state">暂无知识库任务数据</div>
      <div v-else-if="!kbTasks.source_available" class="empty-state">暂无数据源</div>
      <template v-else>
        <div class="stat-grid">
          <div class="stat">
            <span class="stat-label">文档总数</span>
            <strong class="stat-value">{{ kbTasks.total_documents ?? 0 }}</strong>
          </div>
          <div class="stat">
            <span class="stat-label">就绪</span>
            <strong class="stat-value">{{ kbTasks.ready_documents ?? 0 }}</strong>
          </div>
          <div class="stat">
            <span class="stat-label">构建中</span>
            <strong class="stat-value">{{ kbTasks.indexing_documents ?? 0 }}</strong>
          </div>
          <div class="stat">
            <span class="stat-label">失败</span>
            <strong class="stat-value">{{ kbTasks.failed_documents ?? 0 }}</strong>
          </div>
          <div class="stat">
            <span class="stat-label">任务数</span>
            <strong class="stat-value">{{ taskRows.length }}</strong>
          </div>
        </div>
        <el-table :data="taskRows" empty-text="暂无构建任务">
          <el-table-column label="文档" min-width="200">
            <template #default="{ row }">{{ row.title || '—' }}</template>
          </el-table-column>
          <el-table-column label="课程" min-width="160">
            <template #default="{ row }">
              <span class="mono">{{ row.course_id || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="taskStatusType(row.status)">
                {{ taskStatusLabel(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="切片数" width="90" align="right">
            <template #default="{ row }">
              {{ row.chunk_count === null || row.chunk_count === undefined ? '—' : row.chunk_count }}
            </template>
          </el-table-column>
          <el-table-column label="最近索引" width="190">
            <template #default="{ row }">{{ formatTime(row.indexed_at) }}</template>
          </el-table-column>
          <el-table-column label="失败原因" min-width="220">
            <template #default="{ row }">
              <span v-if="row.error_message" class="error-text">{{ row.error_message }}</span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </div>

    <div v-loading="usageLoading" class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Token 用量（近 {{ TOKEN_USAGE_DAYS }} 天）</h3>
          <p class="card-subtitle">按自然日聚合真实 LLM 调用统计，无数据不补 0</p>
        </div>
      </div>
      <div v-if="usageError" class="empty-state">Token 用量加载失败：{{ usageError }}</div>
      <el-alert
        v-else-if="tokenUsage && tokenUsage.available === false"
        type="info"
        :closable="false"
        show-icon
        :title="tokenUsage.reason || '暂无数据源'"
      />
      <el-table v-else-if="usageRows.length" :data="usageRows">
        <el-table-column prop="date" label="日期" min-width="160" />
        <el-table-column prop="tokens" label="tokens" min-width="140" align="right" />
        <el-table-column prop="calls" label="调用次数" min-width="120" align="right" />
      </el-table>
      <div v-else class="empty-state">暂无用量数据</div>
    </div>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}

.stat {
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel-2);
}

.stat-label {
  display: block;
  color: var(--muted);
  font-size: 12px;
}

.stat-value {
  display: block;
  margin-top: 4px;
  color: var(--text);
  font-size: 20px;
  font-weight: 600;
  line-height: 1.2;
}

.error-text {
  color: var(--danger);
}

@media (max-width: 1200px) {
  .stat-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
