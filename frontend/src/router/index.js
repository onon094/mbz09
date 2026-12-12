import { createRouter, createWebHistory } from 'vue-router'

import { setupRouterGuards } from './guards'
import { routes } from './routes'

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    return { top: 0 }
  },
})

setupRouterGuards(router)

export { routes }
export default router
