import { describe, expect, it } from 'vitest'

import { ROLE, ROLE_PERMISSIONS, ALL_PERMISSIONS, PERMISSION, permissionsOfRoles } from '@/config/roles'

describe('角色权限映射', () => {
  it('admin 拥有全部后台权限', () => {
    expect(ROLE_PERMISSIONS[ROLE.ADMIN]).toHaveLength(ALL_PERMISSIONS.length)
    expect(permissionsOfRoles([ROLE.ADMIN]).sort()).toEqual([...ALL_PERMISSIONS].sort())
  })

  it('线索与会话三项与后端 seed_rbac / 需求文档一致', () => {
    // 依据 scripts/seed_rbac.py 的 PERMISSIONS 与需求文档 §162；
    // 前后端码不一致会导致「按钮画得出来、请求 403」。
    expect(PERMISSION.LEAD_READ).toBe('admin:lead:read')
    expect(PERMISSION.LEAD_WRITE).toBe('admin:lead:follow')
    expect(PERMISSION.CONVERSATION_SALES_READ).toBe('admin:conversation:read')
    expect(PERMISSION.CONVERSATION_TEACHING_READ).toBe('admin:conversation:read')
  })

  it('权限码去重：会话两个常量只算一项', () => {
    expect(new Set(ALL_PERMISSIONS).size).toBe(ALL_PERMISSIONS.length)
  })

  it('teacher 仅含课程/题目/知识库/会话读/学情', () => {
    expect(permissionsOfRoles([ROLE.TEACHER]).sort()).toEqual(
      [
        'admin:conversation:read',
        'analytics:read',
        'course:read',
        'knowledge:read',
        'knowledge:write',
        'question:read',
        'question:write',
      ].sort(),
    )
  })

  it('sales 不含题目与知识库权限', () => {
    const codes = permissionsOfRoles([ROLE.SALES])
    expect(codes).toContain('admin:lead:follow')
    expect(codes).toContain('admin:lead:read')
    expect(codes).toContain('admin:conversation:read')
    expect(codes).not.toContain('question:read')
    expect(codes).not.toContain('knowledge:read')
  })

  it('student 不具备任何后台权限', () => {
    expect(permissionsOfRoles([ROLE.STUDENT])).toEqual([])
  })

  it('多角色权限去重合并', () => {
    const codes = permissionsOfRoles([ROLE.SALES, ROLE.SALES, ROLE.TEACHER])
    expect(codes.filter((code) => code === 'course:read')).toHaveLength(1)
    expect(codes.filter((code) => code === 'admin:conversation:read')).toHaveLength(1)
    expect(codes).toContain('admin:lead:read')
  })

  it('未知角色返回空集合，不抛错', () => {
    expect(permissionsOfRoles(['ghost'])).toEqual([])
  })
})
