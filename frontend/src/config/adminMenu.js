import { PERMISSION } from '@/config/roles'

/**
 * 管理后台菜单：只保留 AI 业务管理。
 * 账号与角色由老师平台授权，本平台不提供「用户管理」「角色权限」页面。
 * permissions 为空表示只需后台登录态。
 */
export const adminMenu = [
  {
    key: 'overview',
    label: '概览',
    items: [{ path: '/admin/dashboard', label: '数据概览', permissions: [], phase: 7 }],
  },
  {
    key: 'conversation',
    label: '智能体会话',
    items: [
      {
        path: '/admin/conversations',
        label: '会话记录',
        permissions: [PERMISSION.CONVERSATION_SALES_READ, PERMISSION.CONVERSATION_TEACHING_READ],
        phase: 7,
      },
      { path: '/admin/leads', label: '客户线索', permissions: [PERMISSION.LEAD_READ], phase: 7 },
    ],
  },
  {
    key: 'content',
    label: '教学内容',
    items: [
      { path: '/admin/courses', label: '课程（只读）', permissions: [PERMISSION.COURSE_READ], phase: 7 },
      { path: '/admin/questions', label: '题目管理', permissions: [PERMISSION.QUESTION_READ], phase: 7 },
      { path: '/admin/knowledge', label: '知识库', permissions: [PERMISSION.KNOWLEDGE_READ], phase: 9 },
      { path: '/admin/faq', label: 'FAQ', permissions: [PERMISSION.KNOWLEDGE_READ], phase: 9 },
    ],
  },
  {
    key: 'system',
    label: '系统',
    items: [
      { path: '/admin/analytics', label: '运营分析', permissions: [PERMISSION.ANALYTICS_READ], phase: 9 },
      { path: '/admin/settings', label: '系统设置', permissions: [PERMISSION.SYSTEM_READ], phase: 9 },
      { path: '/admin/monitor', label: '运行监控', permissions: [PERMISSION.SYSTEM_READ], phase: 9 },
    ],
  },
]

/** 按权限过滤菜单；permissions 为数组时满足任一即可。 */
export function filterMenuByPermissions(menu, canAny) {
  return menu
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => !item.permissions.length || canAny(item.permissions)),
    }))
    .filter((group) => group.items.length > 0)
}
