import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'

const routes = [
  { path: '/', name: 'home', component: HomeView, meta: { title: 'Flip Seven · 七连翻' } },
  { path: '/play', name: 'play', component: () => import('./views/PlayView.vue'), meta: { title: '选择牌桌 · Flip Seven' } },
  { path: '/profile', name: 'profile', component: () => import('./views/ProfileView.vue'), meta: { title: '个人中心 · Flip Seven' } },
  { path: '/characters', name: 'characters', component: () => import('./views/CharactersView.vue'), meta: { title: '角色管理 · Flip Seven' } },
  { path: '/wish', name: 'wish', component: () => import('./views/WishView.vue'), meta: { title: '星辉祈愿 · Flip Seven' } },
  { path: '/tasks', name: 'tasks', component: () => import('./views/TasksView.vue'), meta: { title: '每日任务 · Flip Seven' } },
  { path: '/bag', name: 'bag', component: () => import('./views/BagView.vue'), meta: { title: '背包 · Flip Seven' } },
  { path: '/friends', name: 'friends', component: () => import('./views/FriendsView.vue'), meta: { title: '好友 · Flip Seven' } },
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
