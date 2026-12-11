import { describe, expect, it } from 'vitest'

import { buildCoverUrl, isProtectedCover } from '@/utils/cover'

const OSS = 'https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/2da3e8cfcb8f42fbb8f55cc4131eb1f8.jpg'

/**
 * 背景（2026-12-11 实测）：
 * 平台封面所在 OSS 开了 Referer 防盗链，白名单只有 https://www.mbz-edu.cn/。
 * 浏览器直连该地址一律 403，所以前端必须改写成同源代理地址，由代理补 Referer。
 * 这里的用例锁住的就是「哪些该代理、哪些不该代理」这条边界。
 */
describe('课程封面地址解析', () => {
  it('空值返回空串，组件据此走占位图而不发请求', () => {
    expect(buildCoverUrl('')).toBe('')
    expect(buildCoverUrl(null)).toBe('')
    expect(buildCoverUrl(undefined)).toBe('')
    expect(buildCoverUrl('   ')).toBe('')
  })

  it('受防盗链保护的 OSS 地址改写为同源代理并带缩放参数', () => {
    expect(buildCoverUrl(OSS, { width: 640, quality: 80 })).toBe(
      '/cover-proxy/online/2da3e8cfcb8f42fbb8f55cc4131eb1f8.jpg?x-oss-process=image/resize,w_640/quality,q_80',
    )
  })

  it('宽度与质量可按调用方调整', () => {
    expect(buildCoverUrl(OSS, { width: 1440, quality: 70 })).toContain('w_1440/quality,q_70')
  })

  it('外链图片不代理，避免把别人的图也转到本项目域名下', () => {
    const external = 'https://images.example.com/a/b.png'
    expect(buildCoverUrl(external)).toBe(external)
    expect(isProtectedCover(external)).toBe(false)
  })

  it('相对路径与 data URI 原样返回', () => {
    expect(buildCoverUrl('/uploads/course/1.jpg')).toBe('/uploads/course/1.jpg')
    const dataUri = 'data:image/png;base64,iVBORw0KGgo='
    expect(buildCoverUrl(dataUri)).toBe(dataUri)
  })

  it('非法字符串不抛错', () => {
    expect(buildCoverUrl('not a url')).toBe('not a url')
  })
})
