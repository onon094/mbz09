import request from './request'

const pathSegment = (value) => encodeURIComponent(value)

export const leadApi = {
  list: (params) => request.get('/admin/leads', { params }),
  detail: (id) => request.get(`/admin/leads/${pathSegment(id)}`),
  addFollowUp: (id, data) =>
    request.post(`/admin/leads/${pathSegment(id)}/follow-ups`, data),
}

export const conversationApi = {
  list: (params) => request.get('/admin/conversations', { params }),
  detail: (id) => request.get(`/admin/conversations/${pathSegment(id)}`),
}

export const documentApi = {
  list: (params) => request.get('/admin/documents', { params }),
  kbStatus: (params) => request.get('/admin/documents/kb-status', { params }),
  upload: (formData) =>
    request.post('/admin/documents/upload', formData, { timeout: 180000 }),
  rebuild: (data) =>
    request.post('/admin/documents/rebuild', data, { timeout: 180000 }),
  index: (id) =>
    request.post(`/admin/documents/${pathSegment(id)}/index`, null, {
      timeout: 180000,
    }),
  reindex: () =>
    request.post('/admin/documents/reindex', null, { timeout: 180000 }),
}

export const questionApi = {
  list: (params) => request.get('/admin/questions', { params }),
  resetQuota: (studentId, sessionType) =>
    request.post(
      `/admin/students/${pathSegment(studentId)}/practice-quota/reset`,
      { session_type: sessionType },
    ),
}

export const userApi = {
  list: (params) => request.get('/admin/users', { params }),
  create: (data) => request.post('/admin/users', data),
  update: (id, data) => request.put(`/admin/users/${pathSegment(id)}`, data),
  updateStatus: (id, status) =>
    request.patch(`/admin/users/${pathSegment(id)}/status`, { status }),
  assignRoles: (id, roleCodes) =>
    request.put(`/admin/users/${pathSegment(id)}/roles`, { role_codes: roleCodes }),
  resetPassword: (id, password) =>
    request.post(`/admin/users/${pathSegment(id)}/reset-password`, { password }),
  remove: (id) => request.delete(`/admin/users/${pathSegment(id)}`),
  roles: () => request.get('/admin/roles'),
}

export const roleApi = {
  matrix: () => request.get('/admin/roles/matrix'),
  create: (data) => request.post('/admin/roles', data),
  update: (id, data) => request.put(`/admin/roles/${pathSegment(id)}`, data),
  remove: (id) => request.delete(`/admin/roles/${pathSegment(id)}`),
  replacePermissions: (id, permissionCodes) =>
    request.put(`/admin/roles/${pathSegment(id)}/permissions`, {
      permission_codes: permissionCodes,
    }),
}

export const permissionApi = {
  list: () => request.get('/admin/permissions'),
  tree: () => request.get('/admin/permissions/tree'),
  create: (data) => request.post('/admin/permissions', data),
  update: (code, data) =>
    request.put(`/admin/permissions/${pathSegment(code)}`, data),
  remove: (code) => request.delete(`/admin/permissions/${pathSegment(code)}`),
}

export const faqApi = {
  list: (params) => request.get('/admin/faqs', { params }),
  categories: () => request.get('/admin/faqs/categories'),
  detail: (id) => request.get(`/admin/faqs/${pathSegment(id)}`),
  create: (data) => request.post('/admin/faqs', data),
  update: (id, data) => request.put(`/admin/faqs/${pathSegment(id)}`, data),
  remove: (id) => request.delete(`/admin/faqs/${pathSegment(id)}`),
  rebuild: () => request.post('/admin/faqs/rebuild'),
  kbStatus: () => request.get('/admin/faqs/kb-status'),
}

export const auditApi = {
  list: (params) => request.get('/admin/audit-logs', { params }),
  actions: () => request.get('/admin/audit-logs/actions'),
}

export const configApi = {
  get: () => request.get('/admin/config'),
  update: (values) => request.put('/admin/config', { values }),
}

export const monitorApi = {
  health: () => request.get('/admin/monitor/health'),
  kbTasks: () => request.get('/admin/monitor/kb-tasks'),
  tokenUsage: (days = 7) =>
    request.get('/admin/monitor/token-usage', { params: { days } }),
}
