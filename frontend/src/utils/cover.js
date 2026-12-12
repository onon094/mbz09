/**
 * 课程封面地址解析。
 *
 * 为什么需要这一层（实测，2026-12-11）：
 *
 * 老师平台的封面图存放在阿里云 OSS（`gjblog.oss-cn-shenzhen.aliyuncs.com`），
 * 该 bucket 开了 **Referer 防盗链**，白名单只允许 `https://www.mbz-edu.cn/`：
 *
 *   - 不带 Referer              → 403
 *   - Referer 为 localhost      → 403
 *   - Referer 为 www.mbz-edu.cn → 200
 *
 * 浏览器无法伪造 Referer（`referrerpolicy` 只能少发、不能改成别的站点），
 * 所以**直连 OSS 一定拿不到图**，表现为所有卡片都没有封面。
 * 唯一可行方案：由开发服务器 / 网关做一层同源代理，在服务端补上 Referer。
 * 本前端用 `/cover-proxy` 前缀代理（配置见 vite.config.js），
 * 生产环境需要在 nginx 配等价 location（见 docs/cover-proxy.md）。
 *
 * 另外 OSS 的图片处理参数可用：`?x-oss-process=image/resize,w_640/quality,q_80`
 * 能把 1MB 的原图压到 30~50KB，卡片和详情页按需取不同宽度，避免一页拉十几 MB。
 */

/** 受防盗链保护的 OSS 源（可用环境变量覆盖，便于换 bucket）。 */
const COVER_OSS_ORIGIN = (
  import.meta.env.VITE_COVER_OSS_ORIGIN || 'https://gjblog.oss-cn-shenzhen.aliyuncs.com'
).replace(/\/+$/, '')

/** 同源代理前缀；置空字符串表示不代理（此时封面会 403，仅用于排查）。 */
const COVER_PROXY_PREFIX = import.meta.env.VITE_COVER_PROXY_PREFIX ?? '/cover-proxy'

/** 是否给 OSS 图片加缩放参数，节省带宽。 */
const COVER_RESIZE = import.meta.env.VITE_COVER_RESIZE !== 'false'

/**
 * 判断是否为需要代理的 OSS 封面地址。
 * @param {string} url
 */
export function isProtectedCover(url) {
  if (!url) return false
  try {
    return new URL(url).origin === COVER_OSS_ORIGIN
  } catch {
    return false
  }
}

/**
 * 把后端/平台给的封面地址转成浏览器可直接加载的地址。
 *
 * - 空值 → 返回空串（组件据此显示占位图，不请求网络）
 * - 相对路径、data URI → 原样返回
 * - 非受保护域名的外链 → 原样返回（不代理别人的图）
 * - 受保护 OSS → 走同源代理，并按需加缩放参数
 *
 * @param {string} raw 原始地址
 * @param {{width?: number, quality?: number}} [options] 目标宽度（按 2 倍屏取值）
 * @returns {string}
 */
export function buildCoverUrl(raw, { width = 640, quality = 80 } = {}) {
  const url = String(raw || '').trim()
  if (!url) return ''
  if (!/^https?:\/\//i.test(url)) return url
  if (!isProtectedCover(url)) return url
  if (!COVER_PROXY_PREFIX) return url

  let parsed
  try {
    parsed = new URL(url)
  } catch {
    return url
  }

  // OSS 图片处理参数放在 query 上；原图自带的 query 会被这里覆盖。
  const process = COVER_RESIZE
    ? `?x-oss-process=image/resize,w_${Math.round(width)}/quality,q_${Math.round(quality)}`
    : ''

  return `${COVER_PROXY_PREFIX}${parsed.pathname}${process}`
}

export default buildCoverUrl
