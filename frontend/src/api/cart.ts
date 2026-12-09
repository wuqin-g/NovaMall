import { request } from './request'
import type { CartSummary } from '@/types'

/**
 * 购物车接口。
 *
 * 每个写操作都返回完整的购物车视图 —— 这样前端不用"猜"新状态，
 * 也不用自己在前端做加减法（前端算容易和后端不一致）。
 * 代价是多传一点数据，但一致性远比这点带宽值钱。
 */
export const cartApi = {
  get() {
    return request.get<CartSummary>('/cart')
  },

  add(productId: number, quantity = 1) {
    return request.post<CartSummary>('/cart/items', { product_id: productId, quantity })
  },

  /** 改数量或改勾选状态，两者可以只传一个 */
  update(productId: number, payload: { quantity?: number; selected?: boolean }) {
    return request.put<CartSummary>(`/cart/items/${productId}`, payload)
  },

  remove(productId: number) {
    return request.delete<CartSummary>(`/cart/items/${productId}`)
  },

  clear() {
    return request.delete<CartSummary>('/cart')
  },

  selectAll(selected: boolean) {
    return request.put<CartSummary>('/cart/select-all', { selected })
  },
}
