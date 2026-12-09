import { request } from './request'
import type { AvailableCoupons, Coupon, UserCoupon, UserCouponStatus } from '@/types'

export const couponApi = {
  /** 领券中心。已登录时每条会带 received 标记当前用户是否已领 */
  list() {
    return request.get<Coupon[]>('/coupons')
  },

  receive(couponId: number) {
    return request.post<UserCoupon>(`/coupons/${couponId}/receive`)
  },

  mine(status?: UserCouponStatus) {
    return request.get<UserCoupon[]>('/coupons/mine', { params: { status } })
  },

  /** 给定金额可用券 + 推荐最优券 */
  available(amount: string) {
    return request.get<AvailableCoupons>('/coupons/available', { params: { amount } })
  },
}
