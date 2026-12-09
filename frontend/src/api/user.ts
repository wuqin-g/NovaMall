import { request } from './request'
import type { Address, AddressPayload, ProfilePayload, User } from '@/types'

export const userApi = {
  getProfile() {
    return request.get<User>('/users/profile')
  },

  updateProfile(payload: ProfilePayload) {
    return request.put<User>('/users/profile', payload)
  },

  listAddresses() {
    return request.get<Address[]>('/users/addresses')
  },

  createAddress(payload: AddressPayload) {
    return request.post<Address>('/users/addresses', payload)
  },

  updateAddress(id: number, payload: Partial<AddressPayload>) {
    return request.put<Address>(`/users/addresses/${id}`, payload)
  },

  deleteAddress(id: number) {
    return request.delete<null>(`/users/addresses/${id}`)
  },

  /** 设为默认地址：走同一个更新接口，只传 is_default */
  setDefaultAddress(id: number) {
    return request.put<Address>(`/users/addresses/${id}`, { is_default: 1 })
  },
}
