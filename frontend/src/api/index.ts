/* ============================================================
   API 统一出口

   页面里这样用：
     import { productApi, cartApi } from '@/api'
     const page = await productApi.list({ page: 1 })

   为什么要有这一层 index：
   页面只需要记住一个 import 路径。将来拆分或重命名模块时，
   改这里一处即可，不用满项目搜 import。
   ============================================================ */

export { request, http, ApiError, tokenStore, USE_MOCK, API_BASE_URL } from './request'
export { authApi } from './auth'
export { userApi } from './user'
export { productApi } from './product'
export { cartApi } from './cart'
export { orderApi } from './order'
export { couponApi } from './coupon'
export { seckillApi } from './seckill'
export { reviewApi } from './review'
export { fileApi } from './file'
export { adminApi, type AdminProduct } from './admin'
export { setAuthExpiredHandler } from './request'
