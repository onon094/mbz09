<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { conversationApi } from '@/api'
import { cleanParams, errorMessage, formatTime, toUtcIso } from '@/utils/format'

const PAGE_SIZES = [10, 20, 50, 100]
const SOURCE_OPTIONS = [
  { value: 'sales', label: '客服（sales）' },
  { value: 'teaching', label: '助教（teaching）' },
]

const router = useRouter()

const filters = reactive({
  source: 'sales',
  user_id: '',
  dateRange: [],
})
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

function sourceTagType(source) {
  if (source === 'sales') return 'warning'
  if (source === 'teaching') return 'success'
  return 'info'
}

async function loadList() {
  if (!filters.source) {
    ElMessage.warning('请选择来源')
    return
  }
  loading.value = true
  try {
    const [from, to] = Array.isArray(filters.dateRange) ? filters.dateRange : []
    const result = await conversationApi.list(
      cleanParams({
        page: page.value,
        page_size: pageSize.value,
        source: filters.source,
        user_id: filters.user_id.trim(),
        date_from: toUtcIso(from),
        date_to: toUtcIso(to),
      }),
    )
    rows.value = result.items || []
    total.value = result.total || 0
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载失败'))
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  loadList()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadList()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadList()
}

function goDetail(row) {
  router.push({
    name: 'conversation-detail',
    params: { conversationId: row.conversation_id },
  })
}

onMounted(loadList)
</script>

<template>
  <div class="page">
    <div class="card">
      <div class="toolbar">
        <el-select
          v-model="filters.source"
          class="filter-item"
          @change="handleSearch"
        >
          <el-option
            v-for="item in SOURCE_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-input
          v-model="filters.user_id"
          class="filter-item"
          placeholder="学员 user_id"
          clearable
          @keyup.enter="handleSearch"
        />
        <el-date-picker
          v-model="filters.dateRange"
          class="filter-item date-range"
          type="datetimerange"
          range-separator="至"
          start-placeholder="开始时间"
          end-placeholder="结束时间"
        />
        <el-button type="primary" @click="handleSearch">查询</el-button>
        <div class="spacer" />
        <el-button @click="loadList">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">会话列表</h3>
          <p class="card-subtitle">
            来源必填；日期按本地时间选择，查询时转换为 UTC
          </p>
        </div>
      </div>
      <el-table v-loading="loading" :data="rows" empty-text="该来源下暂无会话">
        <el-table-column label="会话 ID" min-width="220">
          <template #default="{ row }">
            <span class="mono">{{ row.conversation_id }}</span>
          </template>
        </el-table-column>
        <el-table-column label="来源" min-width="100">
          <template #default="{ row }">
            <el-tag :type="sourceTagType(row.source)" size="small" effect="plain">
              {{ row.source }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="学员" min-width="180">
          <template #default="{ row }">{{ row.user_id || row.visitor_id || '—' }}</template>
        </el-table-column>
        <el-table-column prop="message_count" label="消息数" width="90" />
        <el-table-column label="开始时间" min-width="180">
          <template #default="{ row }">{{ formatTime(row.first_at) }}</template>
        </el-table-column>
        <el-table-column label="最后消息" min-width="180">
          <template #default="{ row }">{{ formatTime(row.last_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="goDetail(row)">查看</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="PAGE_SIZES"
          :total="total"
          layout="total, sizes, prev, pager, next"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </div>
  </div>
</template>
