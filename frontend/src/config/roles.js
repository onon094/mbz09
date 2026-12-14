/**
 * 角色与权限码（前端展示层临时契约）。
 *
 * 账号来自老师平台授权，本平台不管理用户与角色，因此权限码只覆盖 AI 业务：
 * 课程（只读）、题目、知识库、会话、线索、学情、系统。
 *
 * 后端公布正式权限码后，只改本文件或经 adapters 映射，业务组件不感知。
 */

export const ROLE = {
  STUDENT: 'student',
  TEACHER: 'teacher',
  SALES: 'sales',
  ADMIN: 'admin',
}

export const ROLE_LABELS = {
  [ROLE.STUDENT]: '学员',
  [ROLE.TEACHER]: '教师',
  [ROLE.SALES]: '销售',
  [ROLE.ADMIN]: '管理员',
}

/**
 * 线索与会话三项**必须**与后端一致，否则后端 403、前端却把按钮画出来：
 * 依据 `scripts/seed_rbac.py` 的 PERMISSIONS 与需求文档 §162 的约定。
 * 其余码暂无后端对应实现，属前端展示层占位，后端落地时再对齐。
 */
export const PERMISSION = {
  COURSE_READ: 'course:read',
  QUESTION_READ: 'question:read',
  QUESTION_WRITE: 'question:write',
  LEAD_READ: 'admin:lead:read',
  LEAD_WRITE: 'admin:lead:follow',
  // 后端只有一个会话读权限码，销售/助教来源由后端按角色与 source 过滤。
  CONVERSATION_SALES_READ: 'admin:conversation:read',
  CONVERSATION_TEACHING_READ: 'admin:conversation:read',
  KNOWLEDGE_READ: 'knowledge:read',
  KNOWLEDGE_WRITE: 'knowledge:write',
  ANALYTICS_READ: 'analytics:read',
  SYSTEM_READ: 'system:read',
  // 2026-12-14 后端三期新增（FAQ 管理 / 操作审计），前端菜单待接页面
  FAQ_READ: 'admin:faq:read',
  FAQ_WRITE: 'admin:faq:write',
  AUDIT_READ: 'admin:audit:read',
  // 后端已实现但前端尚未使用的只读码，先登记避免再次出现「码不一致」
  QUESTION_ADMIN_READ: 'admin:question:read',
  DOCUMENT_READ: 'admin:document:read',
  DOCUMENT_INDEX: 'admin:document:index',
  PRACTICE_READ: 'admin:practice:read',
  USER_READ: 'admin:user:read',
  USER_WRITE: 'admin:user:write',
}

/** 去重：会话两个常量指向同一个后端码。 */
export const ALL_PERMISSIONS = [...new Set(Object.values(PERMISSION))]

/** 学员不授予后台权限码，仅通过登录态访问个人学习中心。 */
export const ROLE_PERMISSIONS = {
  [ROLE.ADMIN]: ALL_PERMISSIONS,
  [ROLE.TEACHER]: [
    PERMISSION.COURSE_READ,
    PERMISSION.QUESTION_READ,
    PERMISSION.QUESTION_WRITE,
    PERMISSION.KNOWLEDGE_READ,
    PERMISSION.KNOWLEDGE_WRITE,
    PERMISSION.CONVERSATION_TEACHING_READ,
    PERMISSION.ANALYTICS_READ,
  ],
  [ROLE.SALES]: [
    PERMISSION.COURSE_READ,
    PERMISSION.LEAD_READ,
    PERMISSION.LEAD_WRITE,
    PERMISSION.CONVERSATION_SALES_READ,
  ],
  [ROLE.STUDENT]: [],
}

/** 可进入管理后台的角色（student 与游客不可）。 */
export const BACKOFFICE_ROLES = [ROLE.ADMIN, ROLE.TEACHER, ROLE.SALES]

export function permissionsOfRoles(roles = []) {
  const set = new Set()
  roles.forEach((role) => {
    ;(ROLE_PERMISSIONS[role] || []).forEach((code) => set.add(code))
  })
  return [...set]
}
