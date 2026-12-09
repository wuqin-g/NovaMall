import { request } from './request'
import type {
  AdminOrderQuery,
  AdminProductQuery,
  AdminUserQuery,
  CategoryFlat,
  CategoryPayload,
  Coupon,
  CouponPayload,
  DashboardStats,
  Order,
  Paginated,
  Product,
  ProductDetail,
  ProductPayload,
  User,
} from '@/types'

/** 后台商品列表项：比前台多一个软删除标记 */
export interface AdminProduct extends Product {
  is_deleted: number
}

export interface AdminProductDetail extends ProductDetail {
  is_deleted: number
}

export const adminApi = {
  stats() {
    return request.get<DashboardStats>('/admin/dashboard/stats')
  },

  /* ---------- 商品 ---------- */

  listProducts(query: AdminProductQuery = {}) {
    return request.get<Paginated<AdminProduct>>('/admin/products', { params: query })
  },

  getProductDetail(id: number) {
    return request.get<AdminProductDetail>(`/admin/products/${id}`)
  },

  createProduct(payload: ProductPayload) {
    return request.post<Product>('/admin/products', payload)
  },

  updateProduct(id: number, payload: Partial<ProductPayload>) {
    return request.put<Product>(`/admin/products/${id}`, payload)
  },

  /** 软删除。商品不会被物理删除，历史订单仍能追溯 */
  deleteProduct(id: number) {
    return request.delete<null>(`/admin/products/${id}`)
  },

  setProductStatus(id: number, status: 0 | 1) {
    return request.put<Product>(`/admin/products/${id}/status`, { status })
  },

  /* ---------- 订单 ---------- */

  listOrders(query: AdminOrderQuery = {}) {
    return request.get<Paginated<Order>>('/admin/orders', { params: query })
  },

  shipOrder(orderNo: string) {
    return request.put<Order>(`/admin/orders/${orderNo}/ship`)
  },

  /* ---------- 分类 ---------- */

  listCategories() {
    return request.get<CategoryFlat[]>('/admin/categories')
  },

  createCategory(payload: CategoryPayload) {
    return request.post<CategoryFlat>('/admin/categories', payload)
  },

  updateCategory(id: number, payload: Partial<CategoryPayload>) {
    return request.put<CategoryFlat>(`/admin/categories/${id}`, payload)
  },

  deleteCategory(id: number) {
    return request.delete<null>(`/admin/categories/${id}`)
  },

  /* ---------- 用户 ---------- */

  listUsers(query: AdminUserQuery = {}) {
    return request.get<Paginated<User>>('/admin/users', { params: query })
  },

  setUserStatus(id: number, status: 0 | 1) {
    return request.put<User>(`/admin/users/${id}/status`, { status })
  },

  /* ---------- 优惠券 ---------- */

  listCoupons() {
    return request.get<Coupon[]>('/admin/coupons')
  },

  createCoupon(payload: CouponPayload) {
    return request.post<Coupon>('/admin/coupons', payload)
  },
}
