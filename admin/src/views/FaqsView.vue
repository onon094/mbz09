<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { faqApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { cleanParams, errorMessage } from '@/utils/format'

const auth = useAuthStore()
const canWrite = computed(() => auth.hasPerm(PERM.faqWrite))

const filters = reactive({ category: '', keyword: '' })
const faqs = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const sourceAvailable = ref(true)
const faqBusyId = ref('')

const categories = ref([])
const categoriesLoading = ref(false)
// 后端分类接口返回 [{ code, name }]，提交筛选和新增时必须用 code，展示用 name
const categoryNameMap = computed(() => {
  const map = new Map()
  categories.value.forEach((item) => map.set(item.code, item.name))
  return map
})

const publishing = ref(false)

const faqDialogVisible = ref(false)
const faqDialogMode = ref('create')
const faqSaving = ref(false)
const faqFormRef = ref()
const faqForm = reactive({
  faq_id: '',
  category: '',
  question: '',
  answer: '',
  keywords: '',
})
const isEdit = computed(() => faqDialogMode.value === 'edit')
const faqDialogTitle = computed(() => (isEdit.value ? '编辑 FAQ' : '新增 FAQ'))
const faqRules = {
  category: [{ required: true, message: '请选择或输入分类', trigger: 'change' }],
  question: [
    { required: true, message: '请输入问题', trigger: 'blur' },
    { min: 2, max: 500, message: '问题长度需为 2-500 字', trigger: 'blur' },
  ],
  answer: [
    { required: true, message: '请输入答案', trigger: 'blur' },
    { max: 8000, message: '答案最多 8000 字', trigger: 'blur' },
  ],
  keywords: [{ max: 500, message: '关键词最多 500 字', trigger: 'blur' }],
}

function normalizeCategories(items) {
  if (!Array.isArray(items)) return []
  return items
    .filter((item) => item && item.code)
    .map((item) => ({
      code: String(item.code),
      name: item.name || String(item.code),
    }))
}

function categoryName(code) {
  if (!code) return '—'
  return categoryNameMap.value.get(code) || code
}

function truncate(text, max = 30) {
  const value = String(text || '')
  return value.length > max ? `${value.slice(0, max)}…` : value
}

async function loadCategories() {
  categoriesLoading.value = true
  try {
    categories.value = normalizeCategories(await faqApi.categories())
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载 FAQ 分类失败'))
  } finally {
    categoriesLoading.value = false
  }
}

async function loadFaqs() {
  loading.value = true
  try {
    const data = await faqApi.list(
      cleanParams({
        category: filters.category,
        keyword: filters.keyword.trim(),
        page: page.value,
        page_size: pageSize.value,
      }),
    )
    faqs.value = Array.isArray(data?.items) ? data.items : []
    total.value = Number(data?.total) || 0
    sourceAvailable.value = data?.source_available !== false
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载 FAQ 列表失败'))
  } finally {
    loading.value = false
  }
}

function handleQuery() {
  page.value = 1
  loadFaqs()
}

function handleRefresh() {
  loadFaqs()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadFaqs()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadFaqs()
}

function openCreateFaq() {
  Object.assign(faqForm, {
    faq_id: '',
    category: '',
    question: '',
    answer: '',
    keywords: '',
  })
  faqDialogMode.value = 'create'
  faqDialogVisible.value = true
  nextTick(() => faqFormRef.value?.clearValidate())
}

function openEditFaq(row) {
  Object.assign(faqForm, {
    faq_id: row.faq_id,
    category: row.category || '',
    question: row.question || '',
    answer: row.answer || '',
    keywords: row.keywords || '',
  })
  faqDialogMode.value = 'edit'
  faqDialogVisible.value = true
  nextTick(() => faqFormRef.value?.clearValidate())
}

async function submitFaq() {
  const valid = await faqFormRef.value?.validate().catch(() => false)
  if (!valid) return
  faqSaving.value = true
  try {
    if (isEdit.value) {
      // 问题与分类决定后端 faq_id，编辑时禁止修改，因此只提交答案与关键词
      await faqApi.update(faqForm.faq_id, {
        answer: faqForm.answer.trim(),
        keywords: faqForm.keywords.trim(),
      })
      ElMessage.success('FAQ 已更新')
    } else {
      await faqApi.create({
        category: faqForm.category.trim(),
        question: faqForm.question.trim(),
        answer: faqForm.answer.trim(),
        keywords: faqForm.keywords.trim(),
      })
      ElMessage.success('FAQ 已创建')
    }
    faqDialogVisible.value = false
    await loadFaqs()
  } catch (err) {
    ElMessage.error(errorMessage(err, isEdit.value ? '更新 FAQ 失败' : '创建 FAQ 失败'))
  } finally {
    faqSaving.value = false
  }
}

async function removeFaq(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除 FAQ「${truncate(row.question)}」吗？删除后不可恢复。`,
      '删除 FAQ',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  faqBusyId.value = row.faq_id
  try {
    await faqApi.remove(row.faq_id)
    ElMessage.success('FAQ 已删除')
    if (faqs.value.length === 1 && page.value > 1) page.value -= 1
    await loadFaqs()
  } catch (err) {
    ElMessage.error(errorMessage(err, '删除 FAQ 失败'))
  } finally {
    faqBusyId.value = ''
  }
}

async function publishFaqs() {
  try {
    await ElMessageBox.confirm(
      '将把当前启用的 FAQ 重新发布到销售助手检索文件，确定发布吗？',
      '发布到销售助手',
      { type: 'info', confirmButtonText: '发布' },
    )
  } catch {
    return
  }
  publishing.value = true
  try {
    const result = await faqApi.rebuild()
    const published = Number(result?.published) || 0
    ElMessage.success(`发布成功，共发布 ${published} 条 FAQ`)
    await loadFaqs()
  } catch (err) {
    ElMessage.error(errorMessage(err, '发布 FAQ 失败'))
  } finally {
    publishing.value = false
  }
}

onMounted(() => {
  loadCategories()
  loadFaqs()
})
</script>

<template>
  <section class="page">
    <div class="page-head">
      <div>
        <h2>FAQ 管理</h2>
        <p>维护销售助手常见问题；新增或修改后需发布到销售助手，才会进入检索文件。</p>
      </div>
      <div class="toolbar">
        <el-tag v-if="!canWrite" type="info">只读</el-tag>
        <el-button v-if="canWrite" :loading="publishing" @click="publishFaqs">
          <el-icon><Promotion /></el-icon>
          <span>发布到销售助手</span>
        </el-button>
        <el-button v-if="canWrite" type="primary" @click="openCreateFaq">
          <el-icon><Plus /></el-icon>
          <span>新增 FAQ</span>
        </el-button>
      </div>
    </div>

    <div class="card">
      <el-alert
        v-if="!sourceAvailable"
        type="warning"
        :closable="false"
        show-icon
        title="FAQ 数据源不可用：后端未找到 FAQ 文件，列表可能为空且发布可能失败，请检查后端 FAQ 路径配置。"
        style="margin-bottom: 14px"
      />

      <div class="toolbar">
        <el-select
          v-model="filters.category"
          class="filter-item"
          placeholder="全部分类"
          clearable
          :loading="categoriesLoading"
        >
          <el-option
            v-for="item in categories"
            :key="item.code"
            :label="item.name"
            :value="item.code"
          />
        </el-select>
        <el-input
          v-model="filters.keyword"
          class="filter-item wide"
          placeholder="搜索问题/答案/关键词"
          clearable
          @keyup.enter="handleQuery"
        />
        <el-button type="primary" @click="handleQuery">
          <el-icon><Search /></el-icon>
          <span>查询</span>
        </el-button>
        <el-button @click="handleRefresh">
          <el-icon><Refresh /></el-icon>
          <span>刷新</span>
        </el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="faqs"
        row-key="faq_id"
        empty-text="暂无 FAQ"
        style="margin-top: 14px"
      >
        <el-table-column label="分类" width="140">
          <template #default="{ row }">{{ categoryName(row.category) }}</template>
        </el-table-column>
        <el-table-column prop="question" label="问题" min-width="220" show-overflow-tooltip />
        <el-table-column prop="answer" label="答案" min-width="280" show-overflow-tooltip />
        <el-table-column prop="keywords" label="关键词" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.keywords || '—' }}</template>
        </el-table-column>
        <el-table-column prop="faq_id" label="FAQ ID" width="130">
          <template #default="{ row }">
            <span class="mono small">{{ row.faq_id }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <div v-if="canWrite" class="action-row">
              <el-button link type="primary" size="small" @click="openEditFaq(row)">
                编辑
              </el-button>
              <el-button
                link
                type="danger"
                size="small"
                :disabled="faqBusyId === row.faq_id"
                @click="removeFaq(row)"
              >
                删除
              </el-button>
            </div>
            <span v-else class="muted">只读</span>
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

    <el-dialog
      v-model="faqDialogVisible"
      :title="faqDialogTitle"
      width="640px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="faqFormRef"
        :model="faqForm"
        :rules="faqRules"
        label-width="80px"
        @submit.prevent
      >
        <el-form-item label="分类" prop="category">
          <el-select
            v-model="faqForm.category"
            :disabled="isEdit"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入分类编码"
            :loading="categoriesLoading"
            style="width: 100%"
          >
            <el-option
              v-for="item in categories"
              :key="item.code"
              :label="item.name"
              :value="item.code"
            />
          </el-select>
          <div v-if="!isEdit" class="hint">
            下拉显示分类中文名，提交时使用分类编码；也可以直接输入新的分类编码。
          </div>
        </el-form-item>
        <el-form-item label="问题" prop="question">
          <el-input
            v-model="faqForm.question"
            type="textarea"
            :rows="2"
            :disabled="isEdit"
            maxlength="500"
            show-word-limit
            placeholder="用户可能会问的问题"
          />
          <div v-if="isEdit" class="hint">
            问题与分类决定 FAQ ID，编辑时不可修改；如需更换请新建条目并删除旧条目。
          </div>
        </el-form-item>
        <el-form-item label="答案" prop="answer">
          <el-input
            v-model="faqForm.answer"
            type="textarea"
            :rows="6"
            maxlength="8000"
            show-word-limit
            placeholder="FAQ 的标准回答"
          />
        </el-form-item>
        <el-form-item label="关键词" prop="keywords">
          <el-input
            v-model="faqForm.keywords"
            placeholder="用于检索的关键词，逗号分隔"
            maxlength="500"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="faqDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="faqSaving" @click="submitFaq">
          {{ isEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.action-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px 10px;
}

.action-row .el-button + .el-button {
  margin-left: 0;
}
</style>
