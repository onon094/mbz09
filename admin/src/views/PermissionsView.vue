<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { permissionApi, roleApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { errorMessage } from '@/utils/format'

const auth = useAuthStore()
const canWrite = computed(() => auth.hasPerm(PERM.userWrite))

const activeTab = ref('roles')
const ADMIN_ROLE_CODE = 'admin'
// 线索数据范围用权限码表达：树里不展示这两项，由「数据授权」单选回填其中一个
const DATA_SCOPE_CODES = [PERM.leadRead, PERM.leadReadOwn]
const PERMISSION_CODE_PATTERN = /^admin:[a-z][a-z0-9_]*(:[a-z][a-z0-9_]*){1,2}$/
const ROLE_CODE_PATTERN = /^[a-z][a-z0-9_]{1,49}$/
const treeProps = { label: 'label', children: 'children' }

// ---------------------------------------------------------------- 角色矩阵
const roles = ref([])
const rolesLoading = ref(false)
const roleKeyword = ref('')
const roleBusyId = ref('')

const filteredRoles = computed(() => {
  const keyword = roleKeyword.value.trim().toLowerCase()
  if (!keyword) return roles.value
  return roles.value.filter((role) =>
    [role.role_name, role.role_code].some((value) =>
      String(value || '').toLowerCase().includes(keyword),
    ),
  )
})

function dataScopeOf(role) {
  const permissions = Array.isArray(role.permissions) ? role.permissions : []
  if (permissions.includes(PERM.leadRead)) return 'all'
  if (permissions.includes(PERM.leadReadOwn)) return 'own'
  return 'none'
}

async function loadRoleMatrix() {
  rolesLoading.value = true
  try {
    const list = await roleApi.matrix()
    roles.value = Array.isArray(list) ? list : []
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载角色矩阵失败'))
  } finally {
    rolesLoading.value = false
  }
}

// ---------------------------------------------------------------- 权限码树
const permissionTree = ref([])
const permissionTreeLoading = ref(false)

async function loadPermissionTree() {
  permissionTreeLoading.value = true
  try {
    const tree = await permissionApi.tree()
    permissionTree.value = Array.isArray(tree?.children) ? tree.children : []
  } catch (err) {
    ElMessage.error(errorMessage(err, '加载权限树失败'))
  } finally {
    permissionTreeLoading.value = false
  }
}

async function refreshAll() {
  // 角色修改权限/删除权限码后会互相影响，写操作后统一刷新两边
  await Promise.all([loadRoleMatrix(), loadPermissionTree()])
}

// ---------------------------------------------------------------- 角色新增 / 编辑 / 删除
const roleDialogVisible = ref(false)
const roleDialogMode = ref('create')
const roleSaving = ref(false)
const roleFormRef = ref()
const roleForm = reactive({ role_id: '', role_code: '', role_name: '' })
const roleDialogTitle = computed(() =>
  roleDialogMode.value === 'create' ? '新增角色' : '编辑角色',
)
const roleRules = {
  role_code: [
    { required: true, message: '请输入角色编码', trigger: 'blur' },
    {
      pattern: ROLE_CODE_PATTERN,
      message: '角色编码需小写字母开头，只含小写字母/数字/下划线（2-50 位）',
      trigger: 'blur',
    },
  ],
  role_name: [
    { required: true, message: '请输入角色名称', trigger: 'blur' },
    { max: 100, message: '角色名称最多 100 字', trigger: 'blur' },
  ],
}

function openCreateRole() {
  Object.assign(roleForm, { role_id: '', role_code: '', role_name: '' })
  roleDialogMode.value = 'create'
  roleDialogVisible.value = true
  nextTick(() => roleFormRef.value?.clearValidate())
}

function openEditRole(row) {
  if (row.role_code === ADMIN_ROLE_CODE) return
  Object.assign(roleForm, {
    role_id: row.role_id,
    role_code: row.role_code || '',
    role_name: row.role_name || '',
  })
  roleDialogMode.value = 'edit'
  roleDialogVisible.value = true
  nextTick(() => roleFormRef.value?.clearValidate())
}

async function submitRole() {
  const valid = await roleFormRef.value?.validate().catch(() => false)
  if (!valid) return
  roleSaving.value = true
  try {
    const payload = {
      role_code: roleForm.role_code.trim(),
      role_name: roleForm.role_name.trim(),
    }
    if (roleDialogMode.value === 'create') {
      await roleApi.create(payload)
      ElMessage.success('角色已创建')
    } else {
      await roleApi.update(roleForm.role_id, payload)
      ElMessage.success('角色已更新')
    }
    roleDialogVisible.value = false
    await refreshAll()
  } catch (err) {
    ElMessage.error(errorMessage(err, '保存角色失败'))
  } finally {
    roleSaving.value = false
  }
}

async function removeRole(row) {
  if (row.role_code === ADMIN_ROLE_CODE) return
  try {
    await ElMessageBox.confirm(
      `确定删除角色「${row.role_name}」吗？删除后不可恢复；仍有用户绑定的角色需先解绑。`,
      '删除角色',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  roleBusyId.value = row.role_id
  try {
    await roleApi.remove(row.role_id)
    ElMessage.success('角色已删除')
    await refreshAll()
  } catch (err) {
    ElMessage.error(errorMessage(err, '删除角色失败'))
  } finally {
    roleBusyId.value = ''
  }
}

// ---------------------------------------------------------------- 角色权限抽屉
const drawerVisible = ref(false)
const drawerLoading = ref(false)
const drawerSaving = ref(false)
const drawerRole = ref(null)
const drawerTree = ref([])
const dataAuth = ref('none')
const permTreeRef = ref()
const drawerTreeLoaded = ref(false)
// 打开抽屉时递增，避免连续切换角色时旧请求覆盖新角色的权限树
let drawerRequestSeq = 0

const dataAuthHint = computed(() => {
  if (dataAuth.value === 'all') return '将授予 admin:lead:read：可查看全部线索。'
  if (dataAuth.value === 'own') return '将授予 admin:lead:read:own：仅查看本人负责的线索。'
  return '不授予线索查看权限码。'
})

function resolveDataAuth(permissions) {
  if (permissions.includes(PERM.leadRead)) return 'all'
  if (permissions.includes(PERM.leadReadOwn)) return 'own'
  return 'none'
}

function filterRoleTree(node) {
  if (!node) return null
  if (node.level === 'resource') {
    if (DATA_SCOPE_CODES.includes(node.code)) return null
    return { ...node, children: [] }
  }
  const children = (node.children || []).map(filterRoleTree).filter(Boolean)
  if (!children.length) return null
  return { ...node, children }
}

function buildRoleTree(root) {
  if (!root) return []
  return (root.children || []).map(filterRoleTree).filter(Boolean)
}

async function openRolePermissions(row) {
  const requestSeq = ++drawerRequestSeq
  drawerRole.value = row
  dataAuth.value = resolveDataAuth(Array.isArray(row.permissions) ? row.permissions : [])
  drawerTree.value = []
  drawerTreeLoaded.value = false
  drawerVisible.value = true
  drawerLoading.value = true
  try {
    const tree = await permissionApi.tree()
    if (requestSeq !== drawerRequestSeq) return
    permissionTree.value = Array.isArray(tree?.children) ? tree.children : []
    drawerTree.value = buildRoleTree(tree)
    drawerTreeLoaded.value = true
    await nextTick()
    // 隐藏的线索范围码不在树中，只回填其余权限
    const checkedCodes = (row.permissions || []).filter(
      (code) => !DATA_SCOPE_CODES.includes(code),
    )
    permTreeRef.value?.setCheckedKeys(checkedCodes, false)
  } catch (err) {
    if (requestSeq === drawerRequestSeq) {
      ElMessage.error(errorMessage(err, '加载权限树失败'))
    }
  } finally {
    if (requestSeq === drawerRequestSeq) drawerLoading.value = false
  }
}

async function saveRolePermissions() {
  const role = drawerRole.value
  if (!role) return
  if (!drawerTreeLoaded.value) {
    ElMessage.warning('权限树尚未加载完成，请稍后重试')
    return
  }
  const checkedKeys = permTreeRef.value ? permTreeRef.value.getCheckedKeys(true) : []
  const codes = new Set(checkedKeys)
  if (dataAuth.value === 'all') codes.add(PERM.leadRead)
  if (dataAuth.value === 'own') codes.add(PERM.leadReadOwn)

  if (Number(role.user_count) > 0) {
    try {
      await ElMessageBox.confirm(
        `角色「${role.role_name}」当前关联 ${role.user_count} 个用户，保存后权限会立即生效，确定保存吗？`,
        '确认保存权限',
        { type: 'warning', confirmButtonText: '保存' },
      )
    } catch {
      return
    }
  }

  drawerSaving.value = true
  try {
    await roleApi.replacePermissions(role.role_id, Array.from(codes))
    ElMessage.success('角色权限已保存')
    drawerVisible.value = false
    await refreshAll()
  } catch (err) {
    ElMessage.error(errorMessage(err, '保存角色权限失败'))
  } finally {
    drawerSaving.value = false
  }
}

// ---------------------------------------------------------------- 权限码新增 / 编辑 / 删除
const permDialogVisible = ref(false)
const permDialogMode = ref('create')
const permSaving = ref(false)
const permFormRef = ref()
const permForm = reactive({ code: '', label: '', group: '' })
const permDialogTitle = computed(() =>
  permDialogMode.value === 'create' ? '新增权限码' : '编辑权限码',
)
const permRules = {
  code: [
    { required: true, message: '请输入权限码', trigger: 'blur' },
    {
      pattern: PERMISSION_CODE_PATTERN,
      message: '权限码格式应为 admin:模块:动作（可带 :own）',
      trigger: 'blur',
    },
  ],
  label: [
    { required: true, message: '请输入权限说明', trigger: 'blur' },
    { max: 100, message: '权限说明最多 100 字', trigger: 'blur' },
  ],
  group: [
    { required: true, message: '请输入所属模块', trigger: 'blur' },
    { max: 50, message: '所属模块最多 50 字', trigger: 'blur' },
  ],
}

function openCreatePermission() {
  Object.assign(permForm, { code: '', label: '', group: '自定义' })
  permDialogMode.value = 'create'
  permDialogVisible.value = true
  nextTick(() => permFormRef.value?.clearValidate())
}

function openEditPermission(data, groupLabel) {
  Object.assign(permForm, {
    code: data.code || '',
    label: data.label || '',
    group: groupLabel || '',
  })
  permDialogMode.value = 'edit'
  permDialogVisible.value = true
  nextTick(() => permFormRef.value?.clearValidate())
}

async function submitPermission() {
  const valid = await permFormRef.value?.validate().catch(() => false)
  if (!valid) return
  permSaving.value = true
  try {
    const label = permForm.label.trim()
    const group = permForm.group.trim()
    if (permDialogMode.value === 'create') {
      await permissionApi.create({ code: permForm.code.trim(), label, group })
      ElMessage.success('权限码已创建')
    } else {
      await permissionApi.update(permForm.code, { label, group })
      ElMessage.success('权限码已更新')
    }
    permDialogVisible.value = false
    await refreshAll()
  } catch (err) {
    ElMessage.error(errorMessage(err, '保存权限码失败'))
  } finally {
    permSaving.value = false
  }
}

async function removePermission(data) {
  try {
    await ElMessageBox.confirm(
      `确定删除权限码「${data.code}」吗？删除后会从所有角色中摘除，且不再出现在权限树中。`,
      '删除权限码',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  try {
    await permissionApi.remove(data.code)
    ElMessage.success('权限码已删除')
    await refreshAll()
  } catch (err) {
    ElMessage.error(errorMessage(err, '删除权限码失败'))
  }
}

onMounted(refreshAll)
</script>

<template>
  <section class="page">
    <div class="page-head">
      <div>
        <h2>权限管理</h2>
        <p>维护角色、角色权限与权限码字典；无 user:write 权限时只读。</p>
      </div>
      <el-tag v-if="!canWrite" type="info">只读</el-tag>
    </div>

    <div class="card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="角色管理" name="roles">
          <div class="toolbar">
            <el-input
              v-model="roleKeyword"
              class="filter-item wide"
              placeholder="搜索角色名称或编码"
              clearable
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <el-button @click="refreshAll">
              <el-icon><Refresh /></el-icon>
              <span>刷新</span>
            </el-button>
            <div class="spacer" />
            <el-button v-if="canWrite" type="primary" @click="openCreateRole">
              <el-icon><Plus /></el-icon>
              <span>新增角色</span>
            </el-button>
          </div>

          <el-table
            v-loading="rolesLoading"
            :data="filteredRoles"
            row-key="role_id"
            empty-text="暂无角色"
            style="margin-top: 14px"
          >
            <el-table-column prop="role_name" label="角色名" min-width="140" show-overflow-tooltip />
            <el-table-column prop="role_code" label="编码" min-width="150">
              <template #default="{ row }">
                <span class="mono small">{{ row.role_code }}</span>
              </template>
            </el-table-column>
            <el-table-column label="数据范围" width="110">
              <template #default="{ row }">
                <el-tag v-if="dataScopeOf(row) === 'all'" type="success" size="small">
                  全部
                </el-tag>
                <el-tag v-else-if="dataScopeOf(row) === 'own'" type="warning" size="small">
                  仅本人
                </el-tag>
                <span v-else class="muted">—</span>
              </template>
            </el-table-column>
            <el-table-column prop="user_count" label="关联用户数" width="110" align="center" />
            <el-table-column label="权限数" width="90" align="center">
              <template #default="{ row }">{{ (row.permissions || []).length }}</template>
            </el-table-column>
            <el-table-column label="操作" width="240" fixed="right">
              <template #default="{ row }">
                <div v-if="canWrite" class="action-row">
                  <el-button
                    link
                    type="primary"
                    size="small"
                    @click="openRolePermissions(row)"
                  >
                    配置权限
                  </el-button>
                  <el-button
                    link
                    type="primary"
                    size="small"
                    :disabled="row.role_code === ADMIN_ROLE_CODE"
                    @click="openEditRole(row)"
                  >
                    编辑
                  </el-button>
                  <el-button
                    link
                    type="danger"
                    size="small"
                    :disabled="row.role_code === ADMIN_ROLE_CODE || roleBusyId === row.role_id"
                    @click="removeRole(row)"
                  >
                    删除
                  </el-button>
                </div>
                <span v-else class="muted">只读</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="权限管理" name="permissions">
          <div class="toolbar">
            <span class="hint">
              按「模块 / 资源」展示权限码树；删除权限码会同时从所有角色中摘除。
            </span>
            <div class="spacer" />
            <el-button @click="refreshAll">
              <el-icon><Refresh /></el-icon>
              <span>刷新</span>
            </el-button>
            <el-button v-if="canWrite" type="primary" @click="openCreatePermission">
              <el-icon><Plus /></el-icon>
              <span>新增权限码</span>
            </el-button>
          </div>

          <div v-loading="permissionTreeLoading" class="permission-tree-wrap">
            <el-tree
              :data="permissionTree"
              node-key="key"
              default-expand-all
              :props="treeProps"
              empty-text="暂无权限码"
            >
              <template #default="{ node, data }">
                <div class="perm-node">
                  <el-tag v-if="data.level === 'module'" type="info" size="small" effect="plain">
                    模块
                  </el-tag>
                  <el-tag v-else type="primary" size="small" effect="plain">资源</el-tag>
                  <span class="perm-node-label">{{ data.label }}</span>
                  <span v-if="data.level === 'resource'" class="mono small muted">
                    {{ data.code }}
                  </span>
                  <span class="spacer" />
                  <template v-if="canWrite && data.level === 'resource'">
                    <el-button
                      link
                      type="primary"
                      size="small"
                      @click.stop="openEditPermission(data, node.parent?.data?.label || '')"
                    >
                      编辑
                    </el-button>
                    <el-button
                      link
                      type="danger"
                      size="small"
                      @click.stop="removePermission(data)"
                    >
                      删除
                    </el-button>
                  </template>
                </div>
              </template>
            </el-tree>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog
      v-model="roleDialogVisible"
      :title="roleDialogTitle"
      width="480px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="roleFormRef"
        :model="roleForm"
        :rules="roleRules"
        label-width="96px"
        @submit.prevent
      >
        <el-form-item label="角色编码" prop="role_code">
          <el-input
            v-model="roleForm.role_code"
            placeholder="小写字母开头，如 sales_assistant"
            maxlength="50"
          />
        </el-form-item>
        <el-form-item label="角色名称" prop="role_name">
          <el-input v-model="roleForm.role_name" placeholder="如 销售顾问" maxlength="100" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="roleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="roleSaving" @click="submitRole">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="permDialogVisible"
      :title="permDialogTitle"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="permFormRef"
        :model="permForm"
        :rules="permRules"
        label-width="96px"
        @submit.prevent
      >
        <el-form-item label="权限码" prop="code">
          <el-input
            v-model="permForm.code"
            :disabled="permDialogMode === 'edit'"
            placeholder="例如 admin:faq:write"
            maxlength="100"
          />
        </el-form-item>
        <el-form-item label="权限说明" prop="label">
          <el-input
            v-model="permForm.label"
            placeholder="中文名称，如 编辑并发布 FAQ"
            maxlength="100"
          />
        </el-form-item>
        <el-form-item label="所属模块" prop="group">
          <el-input v-model="permForm.group" placeholder="分组名，如 运营" maxlength="50" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="permDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="permSaving" @click="submitPermission">
          保存
        </el-button>
      </template>
    </el-dialog>

    <el-drawer
      v-model="drawerVisible"
      :title="drawerRole ? `配置角色权限 · ${drawerRole.role_name}` : '配置角色权限'"
      size="520px"
    >
      <div v-loading="drawerLoading" class="drawer-body">
        <div class="card-title">数据授权</div>
        <p class="hint">
          线索数据范围由权限码表达，不再在下方权限树中重复展示：
          全部 = admin:lead:read，仅本人 = admin:lead:read:own。
        </p>
        <el-radio-group v-model="dataAuth" class="auth-radio">
          <el-radio-button value="all">全部</el-radio-button>
          <el-radio-button value="own">仅本人</el-radio-button>
          <el-radio-button value="none">不授予</el-radio-button>
        </el-radio-group>
        <div class="hint auth-hint">{{ dataAuthHint }}</div>

        <div class="card-title drawer-section-title">功能权限</div>
        <el-tree
          ref="permTreeRef"
          :data="drawerTree"
          node-key="key"
          show-checkbox
          default-expand-all
          :props="treeProps"
          empty-text="暂无权限码"
        >
          <template #default="{ data }">
            <span class="perm-tree-label" :class="{ module: data.level === 'module' }">
              <span>{{ data.label }}</span>
              <span v-if="data.level === 'resource'" class="mono small muted">
                {{ data.code }}
              </span>
            </span>
          </template>
        </el-tree>
      </div>
      <template #footer>
        <div class="drawer-footer">
          <el-button @click="drawerVisible = false">取消</el-button>
          <el-button
            type="primary"
            :loading="drawerSaving"
            :disabled="!canWrite || !drawerTreeLoaded"
            @click="saveRolePermissions"
          >
            保存
          </el-button>
        </div>
      </template>
    </el-drawer>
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

.permission-tree-wrap {
  margin-top: 12px;
  min-height: 80px;
}

.perm-node {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding-right: 8px;
}

.perm-node-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.perm-tree-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.perm-tree-label.module {
  font-weight: 600;
}

.drawer-body {
  display: flex;
  flex-direction: column;
}

.auth-radio {
  margin: 12px 0 8px;
}

.auth-hint {
  margin-bottom: 6px;
}

.drawer-section-title {
  margin-top: 20px;
  margin-bottom: 8px;
}

.drawer-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
