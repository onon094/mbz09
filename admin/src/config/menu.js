import { PERM } from './permissions'

export const menuGroups = [
  {
    title: '业务管理',
    icon: 'List',
    items: [
      { name: 'leads', title: '线索管理', icon: 'List', perm: PERM.leadRead },
      {
        name: 'conversations',
        title: '会话查看',
        icon: 'ChatDotRound',
        perm: PERM.conversationRead,
      },
      { name: 'documents', title: '课件与知识库', icon: 'Notebook', perm: PERM.documentRead },
      { name: 'faqs', title: 'FAQ 管理', icon: 'Reading', perm: PERM.faqRead },
    ],
  },
  {
    title: '教学分析',
    icon: 'DataAnalysis',
    items: [
      { name: 'questions', title: '题目查看', icon: 'Document', perm: PERM.questionRead },
      { name: 'analytics', title: '学情分析', icon: 'DataAnalysis', perm: PERM.studentRead },
    ],
  },
  {
    title: '系统管理',
    icon: 'Setting',
    items: [
      { name: 'users', title: '用户管理', icon: 'User', perm: PERM.userRead },
      { name: 'permissions', title: '权限管理', icon: 'Key', perm: PERM.userRead },
      { name: 'audit', title: '审计日志', icon: 'Tickets', perm: PERM.auditRead },
      { name: 'config', title: '系统配置', icon: 'Setting', perm: PERM.configRead },
      { name: 'monitor', title: '系统监控', icon: 'Monitor', perm: PERM.monitorRead },
    ],
  },
]

export function filterMenuGroups(hasPerm) {
  return menuGroups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => !item.perm || hasPerm(item.perm)),
    }))
    .filter((group) => group.items.length > 0)
}
