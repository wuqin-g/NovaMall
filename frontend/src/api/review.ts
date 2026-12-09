import { request } from './request'
import type { CreateReviewPayload, Review } from '@/types'

export const reviewApi = {
  create(payload: CreateReviewPayload) {
    return request.post<Review>('/reviews', payload)
  },
}
