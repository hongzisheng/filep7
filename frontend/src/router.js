import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'

const routes = [
  { path: '/', name: 'home', component: HomeView, meta: { title: 'Flip Seven · 七连翻' } },
  { path: '/play', name: 'play', component: () => import('./views/PlayView.vue'), meta: { title: '选择牌桌 · Flip Seven' } },
  { path: '/profile', name: 'profile', component: () => import('./views/ProfileView.vue'), meta: { title: '个人中心 · Flip Seven' } },
  { path: '/game/:id', name: 'game', component: () => import('./views/GameView.vue'), meta: { title: '牌局中 · Flip Seven' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    return { top: 0 }
  },
})

router.afterEach((to) => {
  document.title = to.meta?.title || 'Flip Seven'
})

export default router
