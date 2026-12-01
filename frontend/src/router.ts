// FROZEN CONTRACT — routes and their owning agents.
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  // FE-READ: timeline variants. Optional query: ?view=list|cards|magazine|continuous&state=unread|all
  { path: '/', name: 'all', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'all' } },
  { path: '/today', name: 'today', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'today' } },
  { path: '/starred', name: 'starred', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'starred' } },
  { path: '/collection/:id(\\d+)', name: 'collection', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'collection' } },
  { path: '/feed/:id(\\d+)', name: 'feed', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'feed' } },
  { path: '/tag/:tag', name: 'tag', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'tag' } },
  { path: '/search', name: 'search', component: () => import('@/views/TimelineView.vue'), meta: { scope: 'search' } },
  { path: '/item/:id(\\d+)', name: 'item', component: () => import('@/views/ReaderView.vue') },
  // FE-POD
  { path: '/podcasts', name: 'podcasts', component: () => import('@/views/PodcastsView.vue') },
  { path: '/podcast/:id(\\d+)', name: 'podcast', component: () => import('@/views/PodcastShowView.vue') },
  // FE-MANAGE. Optional query ?tab=feeds|collections|import|export
  { path: '/manage', name: 'manage', component: () => import('@/views/ManageView.vue') },
  // FE-THEME. Optional query ?tab=appearance|reading|podcasts|users|system|ai
  { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue') },
  // FE-SHELL
  { path: '/:pathMatch(.*)*', name: 'notfound', component: () => import('@/views/NotFoundView.vue') },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(_to, _from, saved) {
    return saved ?? { top: 0 }
  },
})
