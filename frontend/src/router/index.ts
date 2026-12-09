import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'

/* ============================================================
   路由
   ------------------------------------------------------------
   除首页外全部用动态 import() 懒加载 —— 首屏只下载首页需要的代码，
   后台管理的表格和表单不会拖慢用户逛商品的速度。
   ============================================================ */

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/views/HomeView.vue'),
      meta: { title: '首页' },
    },
    {
      path: '/products',
      name: 'products',
      component: () => import('@/views/ProductListView.vue'),
      meta: { title: '全部商品' },
    },
    {
      path: '/products/:id(\\d+)',
      name: 'product-detail',
      component: () => import('@/views/ProductDetailView.vue'),
      meta: { title: '商品详情' },
    },
    {
      path: '/seckill',
      name: 'seckill',
      component: () => import('@/views/SeckillView.vue'),
      meta: { title: '限时秒杀' },
    },
    {
      path: '/coupons',
      name: 'coupons',
      component: () => import('@/views/CouponView.vue'),
      meta: { title: '领券中心' },
    },
    {
      path: '/cart',
      name: 'cart',
      component: () => import('@/views/CartView.vue'),
      meta: { title: '购物车', requiresAuth: true },
    },
    {
      path: '/checkout',
      name: 'checkout',
      component: () => import('@/views/CheckoutView.vue'),
      meta: { title: '确认订单', requiresAuth: true },
    },
    {
      path: '/orders',
      name: 'orders',
      component: () => import('@/views/OrderListView.vue'),
      meta: { title: '我的订单', requiresAuth: true },
    },
    {
      path: '/orders/:orderNo',
      name: 'order-detail',
      component: () => import('@/views/OrderDetailView.vue'),
      meta: { title: '订单详情', requiresAuth: true },
    },
    {
      path: '/profile',
      name: 'profile',
      component: () => import('@/views/ProfileView.vue'),
      meta: { title: '个人中心', requiresAuth: true },
    },
    {
      path: '/profile/addresses',
      name: 'addresses',
      component: () => import('@/views/AddressView.vue'),
      meta: { title: '收货地址', requiresAuth: true },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: '登录', guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/views/RegisterView.vue'),
      meta: { title: '注册', guestOnly: true },
    },

    /* ---------- 后台 ---------- */
    {
      path: '/admin',
      component: () => import('@/views/admin/AdminLayout.vue'),
      meta: { requiresAuth: true, requiresAdmin: true },
      children: [
        {
          path: '',
          name: 'admin-dashboard',
          component: () => import('@/views/admin/DashboardView.vue'),
          meta: { title: '数据看板' },
        },
        {
          path: 'products',
          name: 'admin-products',
          component: () => import('@/views/admin/ProductManageView.vue'),
          meta: { title: '商品管理' },
        },
        {
          path: 'orders',
          name: 'admin-orders',
          component: () => import('@/views/admin/OrderManageView.vue'),
          meta: { title: '订单管理' },
        },
        {
          path: 'categories',
          name: 'admin-categories',
          component: () => import('@/views/admin/CategoryManageView.vue'),
          meta: { title: '分类管理' },
        },
        {
          path: 'users',
          name: 'admin-users',
          component: () => import('@/views/admin/UserManageView.vue'),
          meta: { title: '用户管理' },
        },
        {
          path: 'coupons',
          name: 'admin-coupons',
          component: () => import('@/views/admin/CouponManageView.vue'),
          meta: { title: '优惠券管理' },
        },
      ],
    },

    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
      meta: { title: '页面不存在' },
    },
  ],

  scrollBehavior(_to, _from, savedPosition) {
    // 浏览器前进/后退时恢复原滚动位置，正常跳转回到顶部
    return savedPosition ?? { top: 0 }
  },
})

/* ============================================================
   导航守卫
   ============================================================ */

router.beforeEach(async (to) => {
  const userStore = useUserStore()

  // 刷新页面后内存里的 user 是空的，但 localStorage 里可能还有 token。
  // 必须先尝试恢复一次，否则一刷新就被判定成"未登录"踢到登录页。
  if (!userStore.restored) {
    await userStore.restore()
  }

  if (to.meta.requiresAuth && !userStore.isLoggedIn) {
    toast.info('请先登录')
    // 带上 redirect，登录后回到原来想去的页面
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requiresAdmin && !userStore.isAdmin) {
    toast.error('需要管理员权限')
    return { name: 'home' }
  }

  if (to.meta.guestOnly && userStore.isLoggedIn) {
    return { name: 'home' }
  }

  return true
})

router.afterEach((to) => {
  const title = to.meta.title as string | undefined
  document.title = title ? `${title} · NovaMall` : 'NovaMall · 星云商城'
})

export default router
