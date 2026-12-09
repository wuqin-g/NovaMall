import { request } from './request'
import type {
  Category,
  Paginated,
  Product,
  ProductDetail,
  ProductQuery,
  ReviewListResult,
} from '@/types'

export const productApi = {
  /** 分类树（两级，一次返回全部，不分页） */
  categories() {
    return request.get<Category[]>('/categories')
  },

  list(query: ProductQuery = {}) {
    return request.get<Paginated<Product>>('/products', { params: query })
  },

  hot(limit = 10) {
    return request.get<Product[]>('/products/hot', { params: { limit } })
  },

  detail(id: number) {
    return request.get<ProductDetail>(`/products/${id}`)
  },

  reviews(id: number, page = 1, size = 10) {
    return request.get<ReviewListResult>(`/products/${id}/reviews`, { params: { page, size } })
  },
}
