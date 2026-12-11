import { describe, expect, it } from 'vitest'

import { ROLE, ROLE_PERMISSIONS, ALL_PERMISSIONS, permissionsOfRoles } from '@/config/roles'

describe('角色权限映射（G-10 临时契约）', () => {
  it('admin 拥有全部后台权限', () => {
    expect(ROLE_PERMISSIONS[ROLE.ADMIN]).toHaveLength(ALL_PERMISSIONS.length)
    expect(permissionsOfRoles([ROLE.ADMIN]).sort()).toEqual([...ALL_PERMISSIONS].sort())
  })

  it('teacher 仅含课程/题目/知识库/教学会话/学情', () => {
    expect(permissionsOfRoles([ROLE.TEACHER]).sort()).toEqual(
      [
        'analytics:read',
        'conversation:teaching:read',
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
    expect(codes).toContain('lead:write')
    expect(codes).toContain('conversation:sales:read')
    expect(codes).not.toContain('question:read')
    expect(codes).not.toContain('knowledge:read')
  })

  it('student 不具备任何后台权限', () => {
    expect(permissionsOfRoles([ROLE.STUDENT])).toEqual([])
  })

  it('多角色权限去重合并', () => {
    const codes = permissionsOfRoles([ROLE.SALES, ROLE.SALES, ROLE.TEACHER])
    expect(codes.filter((code) => code === 'course:read')).toHaveLength(1)
    expect(codes).toContain('lead:read')
  })

  it('未知角色返回空集合，不抛错', () => {
    expect(permissionsOfRoles(['ghost'])).toEqual([])
  })
})
