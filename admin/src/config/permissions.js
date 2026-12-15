export const PERM = Object.freeze({
  leadRead: 'admin:lead:read',
  leadReadOwn: 'admin:lead:read:own',
  leadFollow: 'admin:lead:follow',
  conversationRead: 'admin:conversation:read',
  questionRead: 'admin:question:read',
  documentRead: 'admin:document:read',
  documentIndex: 'admin:document:index',
  practiceRead: 'admin:practice:read',
  userRead: 'admin:user:read',
  userWrite: 'admin:user:write',
  studentRead: 'admin:student:read',
  configRead: 'admin:config:read',
  configWrite: 'admin:config:write',
  monitorRead: 'admin:monitor:read',
  auditRead: 'admin:audit:read',
  faqRead: 'admin:faq:read',
  faqWrite: 'admin:faq:write',
})

export const LEAD_SCOPE_CODES = [PERM.leadRead, PERM.leadReadOwn]
