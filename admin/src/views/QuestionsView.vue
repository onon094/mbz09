<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { questionApi } from '@/api'
import { cleanParams, errorMessage, formatTime } from '@/utils/format'

const PAGE_SIZES = [10, 20, 50, 100]
const TYPE_OPTIONS = [
  { value: 'indefinite', label: '不定项选择' },
  { value: 'code', label: '代码填空' },
  { value: 'essay', label: '论述题' },
  { value: 'scenario', label: '场景题' },
]
const STATUS_OPTIONS = [
  { value: 'active', label: '已上架', tag: 'success' },
  { value: 'deprecated', label: '已下架', tag: 'info' },
]
const SESSION_TYPE_LABELS = {
  practice: '自主练习',
  chapter_exam: '章节考试',
}

const filters = reactive({
  question_type: '',
  status: '',
})
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const resettingQuestionId = ref('')

function findOption(options, value) {
  return options.find((item) => item.value === value)
}

function typeLabel(value) {
  return findOption(TYPE_OPTIONS, value)?.label || value || '—'
}

function statusLabel(value) {
  return findOption(STATUS_OPTIONS, value)?.label || value || '—'
}

function statusTagType(value) {
  return findOption(STATUS_OPTIONS, value)?.tag || 'info'
}

function sourceLabel(value) {
  return SESSION_TYPE_LABELS[value] || value || '—'
}

function resetActionLabel(row) {
  return row.session_type === 'chapter_exam' ? '重置考试次数' : '重置练习次数'
}

async function loadList() {
  loading.value = true
  try {
    const result = await questionApi.list(
      cleanParams({
        page: page.value,
        page_size: pageSize.value,
        question_type: filters.question_type,
        status: filters.status,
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

async function handleResetQuota(row) {
  if (!row.student_id || !row.session_type) {
    ElMessage.warning('该题目缺少学员或练习类型信息，无法重置')
    return
  }
  const typeLabel = sourceLabel(row.session_type)
  const actionLabel = resetActionLabel(row)
  try {
    await ElMessageBox.confirm(
      `将把学员 ${row.student_id} 今日的「${typeLabel}」已用次数清零，学员可重新发起${typeLabel}。历史题目、练习记录和作答会全部保留。`,
      actionLabel,
      { type: 'warning', confirmButtonText: '确认重置', cancelButtonText: '取消' },
    )
  } catch {
    return
  }

  resettingQuestionId.value = row.question_id
  try {
    const result = await questionApi.resetQuota(row.student_id, row.session_type)
    if (result.used_before > 0) {
      ElMessage.success(
        `已重置：该学员今日${typeLabel}已用次数 ${result.used_before} 次已清零`,
      )
    } else {
      ElMessage.success(`该学员今日暂无已用的${typeLabel}次数，已记录重置`)
    }
    await loadList()
  } catch (err) {
    ElMessage.error(errorMessage(err, '重置次数失败'))
  } finally {
    resettingQuestionId.value = ''
  }
}

onMounted(loadList)
</script>

<template>
  <div class="page">
    <div class="card">
      <div class="toolbar">
        <el-select
          v-model="filters.question_type"
          class="filter-item"
          placeholder="全部题型"
          clearable
          @change="handleSearch"
        >
          <el-option
            v-for="item in TYPE_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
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
          <h3 class="card-title">题目列表</h3>
          <p class="card-subtitle">
            展开行可查看完整题干、参考答案与解析；可按学员重置当天已用次数（不删除历史数据）
          </p>
        </div>
      </div>
      <el-table
        v-loading="loading"
        :data="rows"
        row-key="question_id"
        empty-text="暂无题目数据"
      >
        <el-table-column type="expand" width="52">
          <template #default="{ row }">
            <div class="expand-panel">
              <div class="expand-label">题干</div>
              <pre class="expand-text">{{ row.question_text || '—' }}</pre>
              <div class="expand-label">参考答案</div>
              <pre class="expand-text">{{ row.reference_answer_text || '—' }}</pre>
              <div class="expand-label">解析</div>
              <pre class="expand-text">{{ row.explanation || '—' }}</pre>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="课程" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.course_title || row.course_id || '—' }}</template>
        </el-table-column>
        <el-table-column label="来源" width="110">
          <template #default="{ row }">{{ sourceLabel(row.session_type) }}</template>
        </el-table-column>
        <el-table-column label="学员" min-width="220">
          <template #default="{ row }">
            <span v-if="row.student_id" class="mono">{{ row.student_id }}</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="题目 ID" min-width="220">
          <template #default="{ row }">
            <span class="mono">{{ row.question_id }}</span>
          </template>
        </el-table-column>
        <el-table-column label="章节" min-width="120">
          <template #default="{ row }">{{ row.chapter_id || '—' }}</template>
        </el-table-column>
        <el-table-column label="题型" width="130">
          <template #default="{ row }">{{ typeLabel(row.question_type) }}</template>
        </el-table-column>
        <el-table-column prop="full_score" label="满分" width="90" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" effect="plain">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="所属练习" min-width="220">
          <template #default="{ row }">
            <span class="mono">{{ row.practice_id }}</span>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="175">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button
              link
              type="warning"
              :disabled="!row.student_id || !row.session_type"
              :loading="resettingQuestionId === row.question_id"
              :title="`重置该学员今日的${sourceLabel(row.session_type)}已用次数`"
              @click="handleResetQuota(row)"
            >
              {{ resetActionLabel(row) }}
            </el-button>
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

<style scoped>
.expand-panel {
  padding: 4px 12px 8px;
  line-height: 1.7;
}

.expand-label {
  margin-bottom: 4px;
  color: var(--text);
  font-weight: 600;
}

.expand-text {
  margin: 0 0 12px;
  padding: 8px 10px;
  color: var(--text-2);
  font-family: inherit;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  background: var(--panel-2);
  border-radius: 6px;
}

.expand-text:last-child {
  margin-bottom: 0;
}
</style>
