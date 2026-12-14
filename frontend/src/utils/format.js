/**
 * 展示层数值格式（D09/D10/D11 统一出口）。
 *
 * 约定（与《学情分析-需求符合性诊断》第五节一致）：
 * - 比率：0~1 小数 → 百分比 2 位小数，`0.1176` → `11.76%`
 * - 分数：2 位小数，`1.0714285714285714` → `1.07`
 * - 计数：整数
 * - 空值：`—`（**不显示 0**，0 表示「真的全错」，null 表示「没有数据」）
 */

const DASH = '—'

/** 0~1 比率 → 百分比文案（2 位小数）。null/NaN → `—`。 */
export function percent2(value) {
  if (value === null || value === undefined || value === '') return DASH
  const num = Number(value)
  if (!Number.isFinite(num)) return DASH
  return `${(num * 100).toFixed(2)}%`
}

/** 分数 → 2 位小数。null/NaN → `—`。 */
export function fixed2(value) {
  if (value === null || value === undefined || value === '') return DASH
  const num = Number(value)
  if (!Number.isFinite(num)) return DASH
  return num.toFixed(2)
}

/** 计数 → 整数字符串。null/NaN → `—`。 */
export function intText(value) {
  if (value === null || value === undefined || value === '') return DASH
  const num = Number(value)
  if (!Number.isFinite(num)) return DASH
  return String(Math.round(num))
}
