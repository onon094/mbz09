<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { userApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { cleanParams, errorMessage, formatTime } from '@/utils/format'

const auth = useAuthStore()
const canWrite = computed(() => auth.hasPerm(PERM.userWrite))

const STATUS_OPTIONS = [
  { value: 'active', label: '启用' },
  { value: 'disabled', label: '禁用' },
]

// 用户名规则与后端 CreateUser/UpdateUser 保持一致
const USERNAME_PATTERN = /^[A-Za-z0-9_.@-]{3,100}$/
const USERNAME_RULES = [
  { required: true, message: '请输入用户名', trigger: 'blur' },
  {
    pattern: USERNAME_PATTERN,
    message: '用户名需 3-100 位，仅允许字母/数字/_.@-',
    trigger: 'blur',
  },
]

const filters = reactive({ keyword: '', status: '' })
const users = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const rowBusyId = ref('')

const roleOptions = ref([])
const rolesLoading = ref(false)

const createVisible = ref(false)
const createSaving = ref(false)
const createFormRef = ref()
const createForm = reactive({
  username: '',
  password: '',
  display_name: '',
  phone: '',
  status: 'active',
  role_codes: [],
})
const createRules = {
  username: USERNAME_RULES,
  password: [
    { required: true, message: '请输入初始密码', trigger: 'blur' },
    { min: 8, max: 128, message: '密码长度需为 8-128 位', trigger: 'blur' },
  ],
  display_name: [{ max: 100, message: '昵称最多 100 字', trigger: 'blur' }],
  phone: [{ max: 20, message: '手机号最多 20 位', trigger: 'blur' }],
}

const editVisible = ref(false)
const editSaving = ref(false)
const editFormRef = ref()
const editTarget = ref(null)
const editForm = reactive({ user_id: '', username: '', display_name: '', phone: '' })
const editRules = {
  username: USERNAME_RULES,
  display_name: [{ max: 100, message: '昵称最多 100 字', trigger: 'blur' }],
  phone: [{ max: 20, message: '手机号最多 20 位', trigger: 'blur' }],
}
// 手机号列表里只有脱敏值，编辑时留空即不修改，避免误清空业务字段
const editPhonePlaceholder = computed(() => {
  const masked = editTarget.value?.phone_masked
  return masked ? `当前 ${masked}，不修改请留空` : '当前未设置，不修改请留空'
})

const rolesVisible = ref(false)
const rolesSaving = ref(false)
const rolesTarget = ref(null)
const rolesForm = reactive({ role_codes: [] })

const resetVisible = ref(false)
const resetSaving = ref(false)
const resetFormRef = ref()
const resetTarget = ref(null)
const resetForm = reactive({ password: '', confirmPassword: '' })
const resetRules = {
  password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, max: 128, message: '密码长度需为 8-128 位', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value !== resetForm.password) {
          callback(new Error('两次输入的密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

function roleOptionLabel(role) {
  return `${role.role_name}（${role.role_code}）`
}

function isSelf(row) {
  return Boolean(auth.user?.user_id) && auth.user.user_id === row.user_id
}

function isBuiltinAdmin(row) {
  return row.username === 'admin'
}

async function loadUsers() {
  loading.value = true
  try {
    const data = await userApi.list(
      cleanParams({
        keyword: filters.keyword.trim(),
        status: filters.status,
        page: page.value,
        page_size: pageSize.value,
      }),
    )
    users.value = Array.isArray(data?.items) ? data.items : []
    total.value = Number(data?.total) || 0
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载用户列表失败'))
  } finally {
    loading.value = false
  }
}

async function loadRoles() {
  rolesLoading.value = true
  try {
    const list = await userApi.roles()
    roleOptions.value = Array.isArray(list) ? list : []
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载角色列表失败'))
  } finally {
    rolesLoading.value = false
  }
}

function handleQuery() {
  page.value = 1
  loadUsers()
}

function handleRefresh() {
  loadUsers()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadUsers()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadUsers()
}

function openCreate() {
  Object.assign(createForm, {
    username: '',
    password: '',
    display_name: '',
    phone: '',
    status: 'active',
    role_codes: [],
  })
  createVisible.value = true
  nextTick(() => createFormRef.value?.clearValidate())
}

async function submitCreate() {
  const valid = await createFormRef.value?.validate().catch(() => false)
  if (!valid) return
  createSaving.value = true
  try {
    await userApi.create({
      username: createForm.username.trim(),
      password: createForm.password,
      display_name: createForm.display_name.trim() || undefined,
      phone: createForm.phone.trim() || undefined,
      status: createForm.status,
      role_codes: [...createForm.role_codes],
    })
    ElMessage.success('用户已创建')
    createVisible.value = false
    await loadUsers()
  } catch (err) {
    ElMessage.error(errorMessage(err, '创建用户失败'))
  } finally {
    createSaving.value = false
  }
}

function openEdit(row) {
  editTarget.value = row
  Object.assign(editForm, {
    user_id: row.user_id,
    username: row.username || '',
    display_name: row.display_name || '',
    phone: '',
  })
  editVisible.value = true
  nextTick(() => editFormRef.value?.clearValidate())
}

async function submitEdit() {
  const valid = await editFormRef.value?.validate().catch(() => false)
  if (!valid) return
  // 只提交非空字段：后端收到空值会清空资料，留空字段保持原值
  const payload = {}
  const username = editForm.username.trim()
  if (username) payload.username = username
  const displayName = editForm.display_name.trim()
  if (displayName) payload.display_name = displayName
  const phone = editForm.phone.trim()
  if (phone) payload.phone = phone
  if (!Object.keys(payload).length) {
    ElMessage.warning('请填写需要修改的字段')
    return
  }
  editSaving.value = true
  try {
    await userApi.update(editForm.user_id, payload)
    ElMessage.success('用户资料已更新')
    editVisible.value = false
    await loadUsers()
  } catch (err) {
    ElMessage.error(errorMessage(err, '更新用户失败'))
  } finally {
    editSaving.value = false
  }
}

function openRoles(row) {
  rolesTarget.value = row
  rolesForm.role_codes = Array.isArray(row.role_codes) ? [...row.role_codes] : []
  rolesVisible.value = true
}

async function submitRoles() {
  if (!rolesTarget.value) return
  rolesSaving.value = true
  try {
    await userApi.assignRoles(rolesTarget.value.user_id, [...rolesForm.role_codes])
    ElMessage.success('角色已更新')
    rolesVisible.value = false
    await loadUsers()
  } catch (err) {
    ElMessage.error(errorMessage(err, '分配角色失败'))
  } finally {
    rolesSaving.value = false
  }
}

function openReset(row) {
  resetTarget.value = row
  Object.assign(resetForm, { password: '', confirmPassword: '' })
  resetVisible.value = true
  nextTick(() => resetFormRef.value?.clearValidate())
}

async function submitReset() {
  const valid = await resetFormRef.value?.validate().catch(() => false)
  if (!valid || !resetTarget.value) return
  resetSaving.value = true
  try {
    await userApi.resetPassword(resetTarget.value.user_id, resetForm.password)
    ElMessage.success('密码已重置')
    resetVisible.value = false
  } catch (err) {
    ElMessage.error(errorMessage(err, '重置密码失败'))
  } finally {
    resetSaving.value = false
  }
}

async function toggleStatus(row) {
  const nextStatus = row.status === 'active' ? 'disabled' : 'active'
  const actionText = nextStatus === 'disabled' ? '禁用' : '启用'
  const message =
    nextStatus === 'disabled'
      ? `确定禁用账号「${row.username}」吗？禁用后该账号将无法登录后台。`
      : `确定启用账号「${row.username}」吗？`
  try {
    await ElMessageBox.confirm(message, `${actionText}账号`, {
      type: 'warning',
      confirmButtonText: actionText,
    })
  } catch {
    return
  }
  rowBusyId.value = row.user_id
  try {
    await userApi.updateStatus(row.user_id, nextStatus)
    ElMessage.success(`账号已${actionText}`)
    await loadUsers()
  } catch (err) {
    ElMessage.error(errorMessage(err, `${actionText}账号失败`))
  } finally {
    rowBusyId.value = ''
  }
}

async function removeUser(row) {
  try {
    await ElMessageBox.confirm(
      `删除账号「${row.username}」后不可恢复。提示：存在业务数据或操作记录的账号只能禁用，无法删除。`,
      '删除账号',
      {
        type: 'warning',
        confirmButtonText: '删除',
      },
    )
  } catch {
    return
  }
  rowBusyId.value = row.user_id
  try {
    await userApi.remove(row.user_id)
    ElMessage.success('账号已删除')
    if (users.value.length === 1 && page.value > 1) page.value -= 1
    await loadUsers()
  } catch (err) {
    ElMessage.error(errorMessage(err, '删除账号失败'))
  } finally {
    rowBusyId.value = ''
  }
}

onMounted(async () => {
  await loadUsers()
  if (canWrite.value) await loadRoles()
})
</script>

<template>
  <section class="page">
    <div class="page-head">
      <div>
        <h2>用户管理</h2>
        <p>管理后台账号、角色与启用状态；有业务数据的账号只能禁用，无法删除。</p>
      </div>
      <div class="toolbar">
        <el-tag v-if="!canWrite" type="info">只读</el-tag>
        <el-button v-if="canWrite" type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          <span>新增用户</span>
        </el-button>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="filters.keyword"
          class="filter-item wide"
          placeholder="搜索用户名/昵称"
          clearable
          @keyup.enter="handleQuery"
        />
        <el-select
          v-model="filters.status"
          class="filter-item"
          placeholder="全部状态"
          clearable
        >
          <el-option
            v-for="option in STATUS_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-button type="primary" @click="handleQuery">
          <el-icon><Search /></el-icon>
          <span>查询</span>
        </el-button>
        <el-button @click="handleRefresh">
          <el-icon><Refresh /></el-icon>
          <span>刷新</span>
        </el-button>
        <div class="spacer" />
        <span v-if="canWrite" class="hint">
          当前登录账号不能禁用或删除；admin 账号不可删除。
        </span>
      </div>

      <el-table
        v-loading="loading"
        :data="users"
        row-key="user_id"
        empty-text="暂无用户"
        style="margin-top: 14px"
      >
        <el-table-column prop="user_id" label="用户 ID" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mono small">{{ row.user_id }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="用户名" min-width="100" show-overflow-tooltip />
        <el-table-column prop="display_name" label="昵称" min-width="90" show-overflow-tooltip>
          <template #default="{ row }">{{ row.display_name || '—' }}</template>
        </el-table-column>
        <el-table-column prop="phone_masked" label="手机" min-width="100">
          <template #default="{ row }">
            <span class="mono small">{{ row.phone_masked || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="130">
          <template #default="{ row }">
            <div v-if="row.role_codes?.length" class="tag-row">
              <el-tag
                v-for="code in row.role_codes"
                :key="code"
                size="small"
                effect="plain"
              >
                {{ code }}
              </el-tag>
            </div>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'danger'" size="small">
              {{ row.status === 'active' ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="290" fixed="right">
          <template #default="{ row }">
            <div v-if="canWrite" class="action-row">
              <el-button link type="primary" size="small" @click="openEdit(row)">
                编辑
              </el-button>
              <el-button link type="primary" size="small" @click="openRoles(row)">
                分配角色
              </el-button>
              <el-button link type="warning" size="small" @click="openReset(row)">
                重置密码
              </el-button>
              <el-button
                link
                :type="row.status === 'active' ? 'warning' : 'success'"
                size="small"
                :disabled="isSelf(row) || rowBusyId === row.user_id"
                @click="toggleStatus(row)"
              >
                {{ row.status === 'active' ? '禁用' : '启用' }}
              </el-button>
              <el-button
                link
                type="danger"
                size="small"
                :disabled="isSelf(row) || isBuiltinAdmin(row) || rowBusyId === row.user_id"
                @click="removeUser(row)"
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
      v-model="createVisible"
      title="新增用户"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="createFormRef"
        :model="createForm"
        :rules="createRules"
        label-width="96px"
        @submit.prevent
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="createForm.username"
            placeholder="3-100 位，仅允许字母/数字/_.@-"
            maxlength="100"
          />
        </el-form-item>
        <el-form-item label="初始密码" prop="password">
          <el-input
            v-model="createForm.password"
            type="password"
            show-password
            placeholder="至少 8 位"
            maxlength="128"
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item label="昵称" prop="display_name">
          <el-input v-model="createForm.display_name" placeholder="可选" maxlength="100" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="createForm.phone" placeholder="可选" maxlength="20" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="createForm.status" style="width: 100%">
            <el-option
              v-for="option in STATUS_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="角色" prop="role_codes">
          <el-select
            v-model="createForm.role_codes"
            multiple
            placeholder="选择角色（可多选）"
            :loading="rolesLoading"
            style="width: 100%"
          >
            <el-option
              v-for="role in roleOptions"
              :key="role.role_code"
              :label="roleOptionLabel(role)"
              :value="role.role_code"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="createSaving" @click="submitCreate">
          创建
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="editVisible"
      title="编辑用户"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="editFormRef"
        :model="editForm"
        :rules="editRules"
        label-width="96px"
        @submit.prevent
      >
        <el-form-item label="用户名" prop="username">
          <el-input v-model="editForm.username" maxlength="100" />
        </el-form-item>
        <el-form-item label="昵称" prop="display_name">
          <el-input v-model="editForm.display_name" maxlength="100" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input
            v-model="editForm.phone"
            :placeholder="editPhonePlaceholder"
            maxlength="20"
          />
          <div class="hint">留空表示不修改手机号；只有非空字段才会提交，避免清空已有资料。</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSaving" @click="submitEdit">
          保存
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="rolesVisible"
      title="分配角色"
      width="480px"
      :close-on-click-modal="false"
    >
      <p class="hint">
        为账号「{{ rolesTarget?.username }}」勾选角色；保存时以勾选结果整份替换当前角色，
        全部取消即清空角色。
      </p>
      <div v-if="rolesLoading" class="hint">角色加载中…</div>
      <div v-else-if="!roleOptions.length" class="hint">
        暂无可分配角色，请先在「权限管理」中创建角色。
      </div>
      <el-checkbox-group v-else v-model="rolesForm.role_codes" class="role-checkboxes">
        <el-checkbox
          v-for="role in roleOptions"
          :key="role.role_code"
          :value="role.role_code"
        >
          {{ roleOptionLabel(role) }}
        </el-checkbox>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="rolesVisible = false">取消</el-button>
        <el-button type="primary" :loading="rolesSaving" @click="submitRoles">
          保存
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="resetVisible"
      title="重置密码"
      width="460px"
      :close-on-click-modal="false"
    >
      <p class="hint">
        将为账号「{{ resetTarget?.username }}」设置新密码，密码长度需为 8-128 位。
      </p>
      <el-form
        ref="resetFormRef"
        :model="resetForm"
        :rules="resetRules"
        label-width="96px"
        @submit.prevent
      >
        <el-form-item label="新密码" prop="password">
          <el-input
            v-model="resetForm.password"
            type="password"
            show-password
            autocomplete="new-password"
            maxlength="128"
          />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="resetForm.confirmPassword"
            type="password"
            show-password
            autocomplete="new-password"
            maxlength="128"
            @keyup.enter="submitReset"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetVisible = false">取消</el-button>
        <el-button type="primary" :loading="resetSaving" @click="submitReset">
          重置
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
  gap: 2px 6px;
}

.action-row .el-button + .el-button {
  margin-left: 0;
}

.role-checkboxes {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  margin-top: 12px;
}
</style>
