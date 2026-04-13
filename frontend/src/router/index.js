import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '评价仪表盘' },
  },
  {
    path: '/evaluate',
    name: 'Evaluate',
    component: () => import('@/views/Evaluate.vue'),
    meta: { title: '实时评价' },
  },
  {
    path: '/batch',
    name: 'Batch',
    component: () => import('@/views/Batch.vue'),
    meta: { title: '批量评价' },
  },
  {
    path: '/results',
    name: 'Results',
    component: () => import('@/views/Results.vue'),
    meta: { title: '评价结果' },
  },
  {
    path: '/results/:id',
    name: 'ResultDetail',
    component: () => import('@/views/ResultDetail.vue'),
    meta: { title: '评价详情' },
  },
  {
    path: '/config',
    name: 'Config',
    component: () => import('@/views/Config.vue'),
    meta: { title: '配置中心' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { title: '页面未找到' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
