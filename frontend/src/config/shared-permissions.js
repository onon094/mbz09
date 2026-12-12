export const SHARED_PERMISSION = Object.freeze({
  leadRead: 'admin:lead:read',
  leadFollow: 'admin:lead:follow',
  conversationRead: 'admin:conversation:read',
})

// 接收后端 /auth/me 返回的 permissions；角色名不能推导服务端授权。
export function canFollowLead(permissions = []) {
  return permissions.includes(SHARED_PERMISSION.leadFollow)
}
