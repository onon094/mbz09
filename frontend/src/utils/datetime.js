/**
 * 时间展示工具。
 *
 * 约定：后端统一存 UTC，前端按 UTC+8 展示。
 * 这里不依赖浏览器本地时区，避免不同机器显示不一致。
 * 所有函数都接受 now 参数，便于测试固定时间。
 */

const CST_OFFSET_MS = 8 * 60 * 60 * 1000
const DAY_MS = 24 * 60 * 60 * 1000

/** 把 UTC 时间平移为 UTC+8 的「墙上时间」，随后用 getUTC* 读取。 */
function toCstDate(input) {
  if (!input) return null
  const date = input instanceof Date ? input : new Date(input)
  if (Number.isNaN(date.getTime())) return null
  return new Date(date.getTime() + CST_OFFSET_MS)
}

function pad(value) {
  return String(value).padStart(2, '0')
}

/**
 * 格式化为 12-10 21:20；跨年时补年份。
 * @param {string|Date|null} input
 * @param {Date} now 用于判断是否跨年
 */
export function formatDateTime(input, now = new Date()) {
  const date = toCstDate(input)
  if (!date) return ''
  const current = toCstDate(now)
  const sameYear = current && date.getUTCFullYear() === current.getUTCFullYear()
  const month = pad(date.getUTCMonth() + 1)
  const day = pad(date.getUTCDate())
  const time = `${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}`
  return sameYear ? `${month}-${day} ${time}` : `${date.getUTCFullYear()}-${month}-${day} ${time}`
}

/**
 * 相对日期：今天 21:20 / 昨天 09:05 / 12-06 17:05。
 * @param {string|Date|null} input
 * @param {Date} now
 */
export function formatRelativeDay(input, now = new Date()) {
  const date = toCstDate(input)
  if (!date) return ''
  const current = toCstDate(now)

  const time = `${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}`
  if (!current) return formatDateTime(input, now)

  const startOfDay = (value) =>
    Date.UTC(value.getUTCFullYear(), value.getUTCMonth(), value.getUTCDate())

  const diffDays = Math.round((startOfDay(current) - startOfDay(date)) / DAY_MS)

  if (diffDays === 0) return `今天 ${time}`
  if (diffDays === 1) return `昨天 ${time}`
  if (diffDays > 1 && diffDays < 7) return `${diffDays} 天前`
  return formatDateTime(input, now)
}

/**
 * 秒转时长文案：12:22 / 1:05:30。
 * @param {number} seconds
 */
export function formatDuration(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  const hour = Math.floor(total / 3600)
  const minute = Math.floor((total % 3600) / 60)
  const second = total % 60
  if (hour > 0) return `${hour}:${pad(minute)}:${pad(second)}`
  return `${minute}:${pad(second)}`
}

/**
 * 秒转中文课程总时长：45 分钟 / 1 小时 28 分 / 2 小时。
 * 用于课程卡片的「课程体量」，与播放器进度条用的 formatDuration 区分开。
 * @param {number} seconds
 */
export function formatDurationCn(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  if (!total) return ''
  const hour = Math.floor(total / 3600)
  const minute = Math.round((total % 3600) / 60)
  if (!hour) return `${Math.max(1, minute)} 分钟`
  if (minute === 60) return `${hour + 1} 小时`
  return minute ? `${hour} 小时 ${minute} 分` : `${hour} 小时`
}
