import { request } from './request'
import type {
  CreateOrderPayload,
  Order,
  OrderPreview,
  OrderPreviewPayload,
  OrderStatus,
  Paginated,
  PageParams,
} from '@/types'

export const orderApi = {
  /**
   * 结算预览：算金额、列可用券、推荐最优券。
   * 【不产生订单】，用户改地址或换券时可以反复调用。
   */
  preview(payload: OrderPreviewPayload) {
    return request.post<OrderPreview>('/orders/preview', payload)
  },

  create(payload: CreateOrderPayload) {
    return request.post<Order>('/orders', payload)
  },

  list(params: PageParams & { status?: OrderStatus } = {}) {
    return request.get<Paginated<Order>>('/orders', { params })
  },

  detail(orderNo: string) {
    return request.get<Order>(`/orders/${orderNo}`)
  },

  pay(orderNo: string) {
    return request.post<Order>(`/orders/${orderNo}/pay`)
  },

  cancel(orderNo: string, reason?: string) {
    return request.post<Order>(`/orders/${orderNo}/cancel`, { reason })
  },

  confirm(orderNo: string) {
    return request.post<Order>(`/orders/${orderNo}/confirm`)
  },
}
