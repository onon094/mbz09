<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { documentApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { cleanParams, errorMessage, formatTime } from '@/utils/format'

const auth = useAuthStore()
const canWrite = computed(() => auth.hasPerm(PERM.documentIndex))

const filters = reactive({
  course_id: '',
  status: '',
})
const documents = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

const kbStatus = ref(null)
const kbLoading = ref(false)
let kbTimer = null

const rebuilding = ref('')
const uploadDialog = ref(false)
const uploading = ref(false)
const uploadRef = ref()
const selectedFile = ref(null)
const uploadForm = reactive({
  course_id: '',
  title: '',
})

const statusOptions = [
  { value: 'pending', label: '待处理', tag: 'info' },
  { value: 'indexing', label: '索引中', tag: 'warning' },
  { value: 'ready', label: '就绪', tag: 'success' },
  { value: 'failed', label: '失败', tag: 'danger' },
]

function statusLabel(status) {
  return statusOptions.find((item) => item.value === status)?.label || status || '—'
}

function statusTag(status) {
  return statusOptions.find((item) => item.value === status)?.tag || 'info'
}

async function loadDocs() {
  loading.value = true
  try {
    const result = await documentApi.list(
      cleanParams({
        course_id: filters.course_id.trim(),
        status: filters.status,
        page: page.value,
        page_size: pageSize.value,
      }),
    )
    documents.value = result.items || []
    total.value = result.total || 0
  } catch (error) {
    ElMessage.error(errorMessage(error, '加载课件列表失败'))
  } finally {
    loading.value = false
  }
}

async function loadKb(silent = false) {
  if (!silent) kbLoading.value = true
  try {
    kbStatus.value = await documentApi.kbStatus()
  } catch (error) {
    kbStatus.value = null
    if (!silent) ElMessage.error(errorMessage(error, '知识库状态加载失败'))
  } finally {
    if (!silent) kbLoading.value = false
  }
}

function search() {
  page.value = 1
  loadDocs()
}

function resetFilters() {
  filters.course_id = ''
  filters.status = ''
  search()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadDocs()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadDocs()
}

function openUpload() {
  resetUpload()
  uploadDialog.value = true
}

function resetUpload() {
  uploadForm.course_id = ''
  uploadForm.title = ''
  selectedFile.value = null
  uploadRef.value?.clearFiles?.()
}

function handleFileChange(uploadFile) {
  if (uploadFile.raw && !uploadFile.name.toLowerCase().endsWith('.md')) {
    ElMessage.warning('仅支持 .md 文件')
    uploadRef.value?.clearFiles?.()
    selectedFile.value = null
    return
  }
  selectedFile.value = uploadFile.raw || null
}

function handleFileRemove() {
  selectedFile.value = null
}

function handleExceed() {
  ElMessage.warning('只能选择一个文件')
}

async function submitUpload() {
  if (uploading.value) return
  if (!uploadForm.course_id.trim()) {
    ElMessage.warning('请填写课程 ID')
    return
  }
  if (!selectedFile.value) {
    ElMessage.warning('请选择 .md 文件')
    return
  }
  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value, selectedFile.value.name)
    formData.append('course_id', uploadForm.course_id.trim())
    if (uploadForm.title.trim()) formData.append('title', uploadForm.title.trim())
    const result = await documentApi.upload(formData)
    const rebuild = result.rebuild || {}
    ElMessage.success(
      `上传成功：处理 ${rebuild.processed ?? 0}，跳过 ${rebuild.skipped ?? 0}，失败 ${rebuild.failed ?? 0}`,
    )
    uploadDialog.value = false
    await Promise.all([loadDocs(), loadKb()])
  } catch (error) {
    ElMessage.error(errorMessage(error, '上传失败'))
  } finally {
    uploading.value = false
  }
}

async function handleRebuild(full) {
  if (rebuilding.value) return
  if (full) {
    try {
      await ElMessageBox.confirm(
        '全量重建会重新计算所有文档的向量，消耗 Embedding 额度，确定继续？',
        '确认全量重建',
        { type: 'warning', confirmButtonText: '确定重建', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
  }
  rebuilding.value = full ? 'full' : 'incremental'
  try {
    const result = await documentApi.rebuild({ force: full })
    ElMessage.success(
      `重建完成：处理 ${result.processed ?? 0}，跳过 ${result.skipped ?? 0}，失败 ${result.failed ?? 0}`,
    )
    await Promise.all([loadDocs(), loadKb()])
  } catch (error) {
    if (error.code === 'CONFLICT') {
      ElMessage.warning('知识库正在构建中，请稍后再试')
    } else {
      ElMessage.error(errorMessage(error, '重建失败'))
    }
    await loadKb(true)
  } finally {
    rebuilding.value = ''
  }
}

onMounted(() => {
  loadDocs()
  loadKb()
  kbTimer = setInterval(() => loadKb(true), 15000)
})

onBeforeUnmount(() => {
  if (kbTimer) clearInterval(kbTimer)
  kbTimer = null
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h2>课件与知识库</h2>
        <p>管理 Markdown 课件，查看向量化状态并触发知识库重建。</p>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="filters.course_id"
          class="filter-item"
          placeholder="课程 ID"
          clearable
          @keyup.enter="search"
        />
        <el-select
          v-model="filters.status"
          class="filter-item"
          placeholder="全部状态"
          clearable
          @change="search"
        >
          <el-option
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-button type="primary" @click="search">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
        <div class="spacer" />
        <template v-if="canWrite">
          <el-button type="primary" @click="openUpload">
            <el-icon><Upload /></el-icon>
            上传课件
          </el-button>
          <el-button
            :loading="rebuilding === 'incremental'"
            :disabled="Boolean(rebuilding)"
            @click="handleRebuild(false)"
          >
            增量重建
          </el-button>
          <el-button
            type="danger"
            plain
            :loading="rebuilding === 'full'"
            :disabled="Boolean(rebuilding)"
            @click="handleRebuild(true)"
          >
            全量重建
          </el-button>
        </template>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">知识库状态</h3>
          <p class="card-subtitle">来自助教 /kb/status 的实时状态，每 15 秒刷新</p>
        </div>
        <div class="kb-actions">
          <el-tag v-if="kbStatus" :type="kbStatus.is_rebuilding ? 'warning' : 'success'">
            {{ kbStatus.is_rebuilding ? '构建中' : '空闲' }}
          </el-tag>
          <el-button text :loading="kbLoading" @click="loadKb()">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </div>

      <el-alert
        v-if="!kbStatus || kbStatus.source_available === false"
        title="暂无数据源：助教 /kb/status 尚未就绪，仅展示本地文档表状态"
        type="warning"
        :closable="false"
        show-icon
      />
      <div v-else class="kb-grid">
        <div class="kb-item">
          <span>文档总数</span>
          <strong>{{ kbStatus.total_documents }}</strong>
        </div>
        <div class="kb-item">
          <span>就绪 / 失败</span>
          <strong>{{ kbStatus.ready_documents }} / {{ kbStatus.failed_documents }}</strong>
        </div>
        <div class="kb-item">
          <span>构建中 / 待处理</span>
          <strong>{{ kbStatus.indexing_documents }} / {{ kbStatus.pending_documents }}</strong>
        </div>
        <div class="kb-item">
          <span>切片总数</span>
          <strong>{{ kbStatus.total_chunks }}</strong>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">课件文档</h3>
          <p class="card-subtitle">仅支持 Markdown 课件；向量化由助教知识库执行</p>
        </div>
      </div>
      <el-table
        v-loading="loading"
        :data="documents"
        empty-text="暂无课件，请先上传 .md 文件"
      >
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="course_id" label="课程 ID" min-width="140" show-overflow-tooltip />
        <el-table-column prop="file_type" label="类型" width="80" />
        <el-table-column prop="version" label="版本" width="80" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusTag(row.status)" effect="plain">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="chunk_count" label="切片数" width="90" />
        <el-table-column label="最近索引" min-width="175">
          <template #default="{ row }">{{ formatTime(row.indexed_at) }}</template>
        </el-table-column>
        <el-table-column label="失败原因" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ row.error_message || '—' }}</template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </div>

    <el-dialog
      v-model="uploadDialog"
      title="上传课件"
      width="540px"
      :close-on-click-modal="false"
      @closed="resetUpload"
    >
      <el-alert
        title="仅支持 Markdown（.md）。PDF 请先离线转换为 md 后再上传。"
        type="info"
        :closable="false"
        show-icon
        class="upload-tip"
      />
      <el-form label-width="86px" class="upload-form">
        <el-form-item label="课程 ID" required>
          <el-input
            v-model="uploadForm.course_id"
            placeholder="外部课程 ID"
            clearable
          />
        </el-form-item>
        <el-form-item label="标题">
          <el-input
            v-model="uploadForm.title"
            placeholder="不填则使用文件名"
            clearable
          />
        </el-form-item>
        <el-form-item label="文件" required>
          <el-upload
            ref="uploadRef"
            action="#"
            accept=".md"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
            :on-exceed="handleExceed"
          >
            <el-button>
              <el-icon><DocumentAdd /></el-icon>
              选择 .md 文件
            </el-button>
            <template #tip>
              <div class="el-upload__tip">上传后会触发增量向量重建，请确认文件内容无误。</div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadDialog = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">
          上传
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.kb-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kb-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.kb-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel-2);
}

.kb-item span {
  color: var(--muted);
  font-size: 12px;
}

.kb-item strong {
  color: var(--text);
  font-size: 22px;
  font-weight: 600;
}

.upload-tip {
  margin-bottom: 18px;
}

.upload-form {
  margin-top: 4px;
}

@media (max-width: 1200px) {
  .kb-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
