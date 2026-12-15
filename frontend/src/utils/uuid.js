/**
 * 浏览器 UUID 工具。
 *
 * 背景：生产站点暂时通过 HTTP 公网 IP 访问，不属于浏览器安全上下文，
 * 此时 Chromium 不提供 crypto.randomUUID（只有 HTTPS/localhost 才有）。
 * 客服会话 ID 必须是服务端可接受的 UUID，因此这里增加非安全上下文的生成路径：
 * 优先 randomUUID，其次 getRandomValues 组装 UUID v4，最后才用 Math.random 兜底。
 */

function getCrypto() {
  return typeof globalThis !== 'undefined' && globalThis.crypto ? globalThis.crypto : undefined
}

/** 用可用的随机源填满 16 个字节；getRandomValues 在非安全上下文也能用。 */
function fillRandomBytes(bytes) {
  const cryptoApi = getCrypto()
  if (cryptoApi && typeof cryptoApi.getRandomValues === 'function') {
    cryptoApi.getRandomValues(bytes)
    return
  }
  for (let index = 0; index < bytes.length; index += 1) {
    bytes[index] = Math.floor(Math.random() * 256)
  }
}

/** 把 16 字节按 8-4-4-4-12 的格式拼成 UUID 字符串。 */
function formatUuid(bytes) {
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0'))
  return [
    hex.slice(0, 4).join(''),
    hex.slice(4, 6).join(''),
    hex.slice(6, 8).join(''),
    hex.slice(8, 10).join(''),
    hex.slice(10, 16).join(''),
  ].join('-')
}

/**
 * 生成 RFC 4122 UUID v4。
 *
 * @returns {string} 例如 8f14e45f-ceea-467f-a3d1-2f5b3a0c9d11
 */
export function newUuid() {
  const cryptoApi = getCrypto()
  if (cryptoApi && typeof cryptoApi.randomUUID === 'function') {
    return cryptoApi.randomUUID()
  }

  const bytes = new Uint8Array(16)
  fillRandomBytes(bytes)
  bytes[6] = (bytes[6] & 0x0f) | 0x40 // 固定版本位为 4
  bytes[8] = (bytes[8] & 0x3f) | 0x80 // 固定 RFC 4122 变体位
  return formatUuid(bytes)
}
