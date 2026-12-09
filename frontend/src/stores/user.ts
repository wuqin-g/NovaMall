import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { authApi, setAuthExpiredHandler, tokenStore } from '@/api'
import type { LoginResult, RegisterPayload, User } from '@/types'

export const useUserStore = defineStore('user', () => {
  const user = ref<User | null>(null)
  const loading = ref(false)

  const isLoggedIn = computed(() => user.value !== null)
  const isAdmin = computed(() => user.value?.role === 'admin')
  const displayName = computed(() => user.value?.nickname || user.value?.username || '')

  /**
   * 是否已经尝试过恢复登录态。
   *
   * 路由守卫需要它：刷新页面时 user 是 null，但 localStorage 里可能还有 token。
   * 不能仅凭 user === null 就判定"未登录"并跳登录页，
   * 否则每次刷新都会被踢出去。必须先尝试恢复一次。
   */
  const restored = ref(false)

  function applyLogin(result: LoginResult) {
    tokenStore.set(result.access_token, result.refresh_token)
    user.value = result.user
    restored.value = true
  }

  async function login(username: string, password: string) {
    loading.value = true
    try {
      const result = await authApi.login(username, password)
      applyLogin(result)
      return result.user
    } finally {
      loading.value = false
    }
  }

  async function register(payload: RegisterPayload) {
    loading.value = true
    try {
      return await authApi.register(payload)
    } finally {
      loading.value = false
    }
  }

  /** 拉当前用户信息。token 失效时会由拦截器自动刷新或抛 401 */
  async function fetchMe() {
    if (!tokenStore.access) {
      user.value = null
      restored.value = true
      return null
    }
    try {
      user.value = await authApi.me()
      return user.value
    } catch {
      // token 彻底失效
      user.value = null
      return null
    } finally {
      restored.value = true
    }
  }

  /** 应用启动时调用一次，恢复登录态 */
  async function restore() {
    if (restored.value) return user.value
    return fetchMe()
  }

  async function logout() {
    const refresh = tokenStore.refresh
    try {
      if (tokenStore.access) await authApi.logout(refresh ?? undefined)
    } catch {
      // 后端登出失败不该阻塞前端登出 —— 本地状态必须清干净
    } finally {
      tokenStore.clear()
      user.value = null
    }
  }

  function updateUser(patch: Partial<User>) {
    if (user.value) user.value = { ...user.value, ...patch }
  }

  /**
   * 注册「登录态彻底失效」的回调。
   *
   * 由 request.ts 在刷新 token 也失败时调用。
   * 这里不能直接 import router（会造成 store ↔ router 循环依赖），
   * 所以用回调注入。
   */
  function bindAuthExpiredHandler(onExpired: () => void) {
    setAuthExpiredHandler(() => {
      user.value = null
      onExpired()
    })
  }

  return {
    user,
    loading,
    restored,
    isLoggedIn,
    isAdmin,
    displayName,
    login,
    register,
    fetchMe,
    restore,
    logout,
    updateUser,
    bindAuthExpiredHandler,
  }
})
