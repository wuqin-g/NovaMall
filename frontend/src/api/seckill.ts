import { request } from './request'
import type { SeckillActivity, SeckillDetail } from '@/types'

export interface SeckillOrderResult {
  activity_id: number
  status: 'queued'
  message: string
  order_no: string | null
}

export const seckillApi = {
  activities() {
    return request.get<SeckillActivity[]>('/seckill/activities')
  },

  detail(id: number) {
    return request.get<SeckillDetail>(`/seckill/activities/${id}`)
  },

  /**
   * 抢购。
   *
   * 返回的是"已排队"，不是"下单成功" —— 真实的秒杀订单由后台任务异步创建。
   * 所以前端不能拿到响应就跳订单页，得轮询或者提示用户稍后查看。
   */
  order(id: number) {
    return request.post<SeckillOrderResult>(`/seckill/activities/${id}/order`)
  },
}
