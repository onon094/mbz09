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

export const PERMISSION = {
  COURSE_READ: 'course:read',
  QUESTION_READ: 'question:read',
  QUESTION_WRITE: 'question:write',
  LEAD_READ: 'lead:read',
  LEAD_WRITE: 'lead:write',
  CONVERSATION_SALES_READ: 'conversation:sales:read',
  CONVERSATION_TEACHING_READ: 'conversation:teaching:read',
  KNOWLEDGE_READ: 'knowledge:read',
  KNOWLEDGE_WRITE: 'knowledge:write',
  ANALYTICS_READ: 'analytics:read',
  SYSTEM_READ: 'system:read',
}

export const ALL_PERMISSIONS = Object.values(PERMISSION)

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
