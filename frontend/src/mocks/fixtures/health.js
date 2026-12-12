/**
 * 健康检查 Mock 数据（明显虚构，仅用于 mock 模式）。
 * 真实模式下不会加载这些值。
 */
export const healthFixture = {
  status: 'ok',
  app: 'mabangzhi-ai-platform',
  version: '0.1.0-mock',
  env: 'mock',
}

export const readyFixture = {
  status: 'ready',
  checks: { db: 'ok', redis: 'disabled' },
}

export const notReadyFixture = {
  status: 'not_ready',
  checks: { db: 'unavailable', redis: 'disabled' },
}
