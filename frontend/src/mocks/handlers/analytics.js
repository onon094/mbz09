import { MOCK_PROFILE, MOCK_TREND, MOCK_WEAKNESSES } from '../fixtures/analytics'

/** 学情分析 Mock（键 analytics/*）。 */
export const analyticsHandlers = {
  async 'analytics/profile'() {
    return { __delay: 200, __data: MOCK_PROFILE }
  },

  async 'analytics/trend'() {
    return { __delay: 220, __data: MOCK_TREND }
  },

  async 'analytics/weaknesses'() {
    return { __delay: 200, __data: MOCK_WEAKNESSES }
  },
}
