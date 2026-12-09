import { request } from './request'
import type { LoginResult, RefreshResult, RegisterPayload, User } from '@/types'

export const authApi = {
  register(payload: RegisterPayload) {
    return request.post<User>('/auth/register', payload)
  },

  login(username: string, password: string) {
    return request.post<LoginResult>('/auth/login', { username, password })
  },

  /**
   * 刷新令牌。
   *
   * ⚠️ 业务代码里【不要直接调用它】。
   *    access token 过期时，api/request.ts 的响应拦截器会自动处理，
   *    并对并发请求做排队。手动调用会破坏那套机制，
   *    还会因为 refresh token 轮换而把登录态搞坏。
   *    这里导出只是为了在「手动测试刷新流程」时能用。
   */
  refresh(refreshToken: string) {
    return request.post<RefreshResult>('/auth/refresh', { refresh_token: refreshToken })
  },

  logout(refreshToken?: string) {
    return request.post<null>('/auth/logout', { refresh_token: refreshToken })
  },

  me() {
    return request.get<User>('/auth/me')
  },
}
