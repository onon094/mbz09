<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { leadApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { cleanParams, errorMessage, formatTime } from '@/utils/format'

const PAGE_SIZES = [10, 20, 50, 100]
const STATUS_OPTIONS = [
  { value: 'new', label: '新线索', tag: 'info' },
  { value: 'contacted', label: '已联系', tag: 'warning' },
  { value: 'converted', label: '已转化', tag: 'success' },
  { value: 'closed', label: '已关闭', tag: 'danger' },
]

const router = useRouter()
const auth = useAuthStore()

const filters = reactive({
  keyword: '',
  status: '',
  source: '',
  category_id: '',
  vip_registered: '',
})
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

const scopeText = computed(() => {
  if (auth.hasPerm(PERM.leadRead)) return '全部'
  if (auth.hasPerm(PERM.leadReadOwn)) return '仅本人'
  return '无权限'
})
const scopeTagType = computed(() => {
  if (auth.hasPerm(PERM.leadRead)) return 'success'
  if (auth.hasPerm(PERM.leadReadOwn)) return 'warning'
  return 'info'
})

function findStatus(status) {
  return STATUS_OPTIONS.find((item) => item.value === status)
}

function statusLabel(status) {
  return findStatus(status)?.label || status || '—'
}

function statusTagType(status) {
  return findStatus(status)?.tag || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const result = await leadApi.list(
      cleanParams({
        page: page.value,
        page_size: pageSize.value,
        keyword: filters.keyword.trim(),
        status: filters.status,
        source: filters.source.trim(),
        category_id: filters.category_id.trim(),
        vip_registered: filters.vip_registered,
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

function handleReset() {
  filters.keyword = ''
  filters.status = ''
  filters.source = ''
  filters.category_id = ''
  filters.vip_registered = ''
  handleSearch()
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
  router.push({ name: 'lead-detail', params: { leadId: row.lead_id } })
}

onMounted(loadList)
</script>

<template>
  <div class="page">
    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="filters.keyword"
          class="filter-item wide"
          placeholder="姓名 / 电话 / 联系方式"
          clearable
          @keyup.enter="handleSearch"
        />
        <el-select
          v-model="filters.status"
          class="filter-item"
          placeholder="全部状态"
          clearable
          @change="handleSearch"
        >
          <el-option
            v-for="item in STATUS_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-input
          v-model="filters.source"
          class="filter-item"
          placeholder="来源（如 sales）"
          clearable
          @keyup.enter="handleSearch"
        />
        <el-input
          v-model="filters.category_id"
          class="filter-item wide"
          placeholder="方向（category_id）"
          clearable
          @keyup.enter="handleSearch"
        />
        <el-select
          v-model="filters.vip_registered"
          class="filter-item"
          placeholder="是否已报 VIP"
          clearable
          @change="handleSearch"
        >
          <el-option label="已报 VIP" :value="true" />
          <el-option label="未报 VIP" :value="false" />
        </el-select>
        <el-button type="primary" @click="handleSearch">查询</el-button>
        <el-button @click="handleReset">重置</el-button>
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
          <h3 class="card-title">线索列表</h3>
          <p class="card-subtitle">电话已脱敏，点击“详情”查看跟进历史</p>
        </div>
        <el-tag :type="scopeTagType" effect="plain">数据范围：{{ scopeText }}</el-tag>
      </div>
      <el-table v-loading="loading" :data="rows" empty-text="暂无线索数据">
        <el-table-column label="姓名" min-width="110">
          <template #default="{ row }">{{ row.name || '—' }}</template>
        </el-table-column>
        <el-table-column label="电话（脱敏）" min-width="140">
          <template #default="{ row }">{{ row.phone_masked || '—' }}</template>
        </el-table-column>
        <el-table-column label="来源" min-width="90">
          <template #default="{ row }">
            <el-tag v-if="row.source" size="small" effect="plain">{{ row.source }}</el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="100">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" effect="plain">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="VIP" min-width="80">
          <template #default="{ row }">
            <el-tag v-if="row.vip_registered" type="success" effect="plain">已开通</el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="负责销售" min-width="130">
          <template #default="{ row }">{{ row.sales_user_id || '—' }}</template>
        </el-table-column>
        <el-table-column label="最近跟进" min-width="180">
          <template #default="{ row }">{{ formatTime(row.last_follow_up_at) }}</template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="180">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="goDetail(row)">详情</el-button>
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
