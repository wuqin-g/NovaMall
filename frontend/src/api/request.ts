/* ============================================================
   HTTP 客户端
   ------------------------------------------------------------
   这个文件是整个前端最需要小心写的地方。它负责三件事：

   1. 统一注入 Authorization 头
   2. 统一解包后端响应体，统一抛错
   3. ★ access token 过期时自动刷新，并把并发请求排队等它

   第 3 点是重点。写错了会出现典型的线上事故：
   「用户打开页面，5 个请求同时 401，前端连发 5 次刷新，
     第 1 次刷新成功把 refresh token 轮换掉，剩下 4 次用旧 token 刷新全部失败，
     用户莫名其妙被踢到登录页。」
   ============================================================ */

import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios'
import type { ApiResponse, RefreshResult } from '@/types'
import { mockAdapter } from '@/mock'

/* ------------------------------------------------------------
   配置
   ------------------------------------------------------------ */

export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

/** 后端返回的原始错误体 */
interface RawErrorBody {
  code?: number
  message?: string
  detail?: unknown
}

/**
 * 业务错误。
 *
 * 后端同时用了 HTTP 状态码和业务 code 两套体系：
 *   HTTP 401 + code 2009 = 「登录状态已失效」
 *   HTTP 400 + code 3003 = 「库存不足」
 *
 * 业务上要区分具体原因时看 code，要做通用处理（比如跳登录）时看 status。
 */
export class ApiError extends Error {
  readonly code: number
  readonly status: number

  constructor(message: string, code: number, status: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }

  /** 是否是需要重新登录的错误 */
  get isAuthError(): boolean {
    return this.status === 401
  }

  /** 是否是网络层面的失败（后端没起来 / 断网） */
  get isNetworkError(): boolean {
    return this.status === 0
  }
}

/* ------------------------------------------------------------
   Token 存储
   ------------------------------------------------------------ */

const ACCESS_TOKEN_KEY = 'novamall.access_token'
const REFRESH_TOKEN_KEY = 'novamall.refresh_token'

/**
 * ⚠️ 用 localStorage 存 token 是有取舍的：
 *   - 优点：刷新页面不丢登录态，实现简单
 *   - 缺点：任何 XSS 都能直接读走
 *
 * 更安全的做法是 refresh token 放 httpOnly cookie（JS 读不到），
 * access token 只放内存。本项目选 localStorage 是为了让你能直观地
 * 在 DevTools 里看到 token、手动改它来测试 401 流程。
 */
export const tokenStore = {
  get access() {
    return localStorage.getItem(ACCESS_TOKEN_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_TOKEN_KEY)
  },
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  },
  /** 刷新时只换 access，refresh 在轮换策略下也会变 */
  setAccess(access: string) {
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
  },
  clear() {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  },
}

/* ------------------------------------------------------------
   主实例
   ------------------------------------------------------------ */

export const http: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
  // mock 模式下换掉底层适配器：所有请求由本地假数据接管，
  // 一个字节都不会发到网络上。api/ 里的函数一行都不用改。
  ...(USE_MOCK ? { adapter: mockAdapter } : {}),
})

/**
 * 专门用来发刷新请求的裸实例。
 *
 * ⚠️ 必须用独立的实例，不能用上面的 http。
 * 否则刷新请求本身返回 401 时会再次触发刷新拦截器 → 无限递归。
 * 也正因如此，它不挂任何拦截器。
 */
const refreshClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

/* ------------------------------------------------------------
   请求拦截器：注入 token
   ------------------------------------------------------------ */

http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStore.access
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

/* ------------------------------------------------------------
   响应拦截器：解包 + 错误归一
   ------------------------------------------------------------ */

/** 从各种可能的错误体里抠出可读信息 */
function extractError(error: AxiosError<RawErrorBody>): { message: string; code: number } {
  const status = error.response?.status
  const body = error.response?.data

  // 后端返回了我们约定的统一响应体
  if (body && typeof body === 'object') {
    if (typeof body.message === 'string' && body.message) {
      return { message: body.message, code: body.code ?? 0 }
    }
    // FastAPI 的 422 校验错误：{"detail": [{"loc": [...], "msg": "..."}]}
    // 这种格式和我们的统一响应体不一样，需要单独拆
    if (Array.isArray(body.detail)) {
      const first = body.detail[0] as { msg?: string; loc?: unknown[] } | undefined
      const field = Array.isArray(first?.loc) ? first.loc[first.loc.length - 1] : ''
      const msg = first?.msg ?? '参数校验失败'
      return { message: field ? `${field}: ${msg}` : msg, code: 1001 }
    }
  }

  // 网络层错误
  if (!status) {
    if (error.code === 'ECONNABORTED') {
      return { message: '请求超时，请检查后端服务是否正常', code: -1 }
    }
    return { message: '无法连接后端服务，请确认后端已启动（http://localhost:8000）', code: -1 }
  }

  const fallback: Record<number, string> = {
    400: '请求参数有误',
    401: '登录状态已失效，请重新登录',
    403: '没有权限执行此操作',
    404: '请求的资源不存在',
    422: '请求参数校验失败',
    429: '操作太频繁了，请稍后再试',
    500: '服务器开小差了，请稍后再试',
  }
  return { message: fallback[status] ?? `请求失败（HTTP ${status}）`, code: 0 }
}

/* ------------------------------------------------------------
   ★ Token 刷新队列
   ------------------------------------------------------------ */

/**
 * 全局共享的刷新 Promise。
 *
 * 这是整个方案的巧妙之处：**不需要手动维护一个等待队列数组**。
 *
 * 当第 1 个请求遇到 401 时，它创建一个 Promise 存进 refreshPromise 并发起刷新。
 * 紧接着第 2~5 个请求也遇到 401，它们进来看到 refreshPromise 已经有值了，
 * 就直接 await 同一个 Promise。于是 5 个请求只触发了 1 次刷新，
 * 刷新完成后 5 个请求一起拿到新 token 重试。
 *
 * 比手写 pendingQueue.push(config) 那种写法简洁得多，也不容易漏掉边界情况。
 */
let refreshPromise: Promise<string> | null = null

/** 刷新失败后的回调（由 stores/user 注册，用来清状态 + 跳登录页） */
let onAuthExpired: (() => void) | null = null
export function setAuthExpiredHandler(handler: () => void) {
  onAuthExpired = handler
}

async function refreshAccessToken(): Promise<string> {
  // 已经有刷新在途，搭车等结果
  if (refreshPromise) return refreshPromise

  refreshPromise = (async () => {
    const refreshToken = tokenStore.refresh
    if (!refreshToken) {
      throw new ApiError('没有 refresh token', 2009, 401)
    }

    const { data } = await refreshClient.post<ApiResponse<RefreshResult>>('/auth/refresh', {
      refresh_token: refreshToken,
    })

    if (data.code !== 0 || !data.data) {
      throw new ApiError(data.message || '刷新登录状态失败', data.code, 401)
    }

    // 后端做了 refresh token 轮换，新旧 refresh 都要更新
    tokenStore.set(data.data.access_token, data.data.refresh_token)
    return data.data.access_token
  })()

  try {
    return await refreshPromise
  } finally {
    // ★ 无论成功失败都要清空，否则失败后所有请求都会拿到一个
    //   永远 reject 的 Promise，页面再也登录不上
    refreshPromise = null
  }
}

/* ------------------------------------------------------------
   响应拦截器
   ------------------------------------------------------------ */

/** 标记这是刷新后重试的请求，防止无限重试 */
interface RetriableConfig extends InternalAxiosRequestConfig {
  _retried?: boolean
}

http.interceptors.response.use(
  // ---------- 成功 ----------
  (response: AxiosResponse<ApiResponse<unknown>>) => {
    const body = response.data

    // 后端约定 code === 0 为成功。
    // 如果 HTTP 200 但 code 非 0（理论上不该发生），也当错误处理。
    if (body && typeof body === 'object' && 'code' in body) {
      if (body.code !== 0) {
        throw new ApiError(body.message || '请求失败', body.code, response.status)
      }
      // ★ 解包：调用方直接拿到 data，不用每次写 res.data.data
      return body.data as never
    }

    // 不是统一响应体的（比如 /health），原样返回
    return body as never
  },

  // ---------- 失败 ----------
  async (error: AxiosError<RawErrorBody>) => {
    const status = error.response?.status
    const config = error.config as RetriableConfig | undefined

    const isAuthEndpoint =
      config?.url?.includes('/auth/refresh') || config?.url?.includes('/auth/login')

    // 401 且不是认证接口本身、且没重试过 → 尝试刷新
    if (status === 401 && config && !config._retried && !isAuthEndpoint) {
      config._retried = true

      try {
        const newToken = await refreshAccessToken()
        // 用新 token 重放原请求
        config.headers.Authorization = `Bearer ${newToken}`
        return http.request(config)
      } catch {
        // 刷新失败：登录态彻底失效。
        // mock 模式下不清 token —— 这样你在 mock 里刷新页面不会掉登录。
        if (!USE_MOCK) {
          tokenStore.clear()
          onAuthExpired?.()
        }
        const { message, code } = extractError(error)
        return Promise.reject(new ApiError(message, code || 2009, 401))
      }
    }

    const { message, code } = extractError(error)
    return Promise.reject(new ApiError(message, code, status ?? 0))
  },
)

/* ------------------------------------------------------------
   类型化的请求门面
   ------------------------------------------------------------
   拦截器已经把 { code, message, data } 解包成了 data 本身，
   但 TypeScript 不知道这件事 —— axios 的类型签名仍然认为
   返回值是 AxiosResponse<T>。

   与其在拦截器里用 as any 糊弄类型系统，不如在这里显式声明一次：
   「经过本实例的响应，就是 data 本身」。api/ 模块里调用就干净了：

     const page = await request.get<Paginated<Product>>('/products', { params })
     // page 的类型就是 Paginated<Product>
   ------------------------------------------------------------ */

export const request = {
  get<T>(url: string, config?: Parameters<AxiosInstance['get']>[1]): Promise<T> {
    return http.get(url, config) as unknown as Promise<T>
  },
  post<T>(url: string, data?: unknown, config?: Parameters<AxiosInstance['post']>[2]): Promise<T> {
    return http.post(url, data, config) as unknown as Promise<T>
  },
  put<T>(url: string, data?: unknown, config?: Parameters<AxiosInstance['put']>[2]): Promise<T> {
    return http.put(url, data, config) as unknown as Promise<T>
  },
  patch<T>(url: string, data?: unknown, config?: Parameters<AxiosInstance['patch']>[2]): Promise<T> {
    return http.patch(url, data, config) as unknown as Promise<T>
  },
  delete<T>(url: string, config?: Parameters<AxiosInstance['delete']>[1]): Promise<T> {
    return http.delete(url, config) as unknown as Promise<T>
  },
}
