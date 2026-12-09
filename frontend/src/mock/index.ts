/* ============================================================
   Mock 适配器
   ------------------------------------------------------------
   原理：替换 axios 的底层 adapter。

   axios 的请求最终都会走到一个 adapter（浏览器里默认是 XHR）。
   我们把它换成一个纯函数，请求就一个字节都不会发到网络上，
   而是直接在本地路由表里匹配、执行、返回。

   这样做的最大好处是：src/api/ 里的函数一行都不用改。
   mock 和真实请求走的是同一套调用代码、同一套拦截器
   （包括 token 刷新逻辑也能被真实地测到）。

   切换方式：.env.development 里 VITE_USE_MOCK=true / false
   ============================================================ */

import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { AxiosError, AxiosHeaders } from 'axios'
import type { ApiResponse } from '@/types'
import { routes, type MockContext } from './handlers'
import { mockState } from './state'
import { MockError } from './errors'

export { MockError, fail } from './errors'

/* ------------------------------------------------------------
   路由匹配
   ------------------------------------------------------------ */

/** 把 '/products/:id' 编译成正则 + 参数名列表 */
function compile(pattern: string) {
  const names: string[] = []
  const source = pattern
    .replace(/\/+$/, '')
    .replace(/:([A-Za-z_]\w*)/g, (_, name: string) => {
      names.push(name)
      return '([^/]+)'
    })
    .replace(/\//g, '\\/')
  return { regex: new RegExp(`^${source}$`), names }
}

const compiled = routes.map((r) => ({
  ...r,
  ...compile(r.path),
}))

function matchRoute(method: string, path: string) {
  const m = method.toUpperCase()
  for (const r of compiled) {
    if (r.method !== m) continue
    const hit = r.regex.exec(path)
    if (!hit) continue
    const params: Record<string, string> = {}
    r.names.forEach((name, i) => {
      params[name] = decodeURIComponent(hit[i + 1] ?? '')
    })
    return { route: r, params }
  }
  return null
}

/* ------------------------------------------------------------
   工具
   ------------------------------------------------------------ */

function parseQuery(config: InternalAxiosRequestConfig): Record<string, string> {
  const out: Record<string, string> = {}

  // axios 会把 params 放在 config.params 里（对象形式）
  const raw = config.params as Record<string, unknown> | undefined
  if (raw && typeof raw === 'object') {
    for (const [k, v] of Object.entries(raw)) {
      if (v !== undefined && v !== null && v !== '') out[k] = String(v)
    }
  }

  // 也有人直接把 query 拼在 url 上
  const qIndex = config.url?.indexOf('?') ?? -1
  if (config.url && qIndex >= 0) {
    const search = new URLSearchParams(config.url.slice(qIndex + 1))
    search.forEach((v, k) => {
      out[k] = v
    })
  }

  return out
}

function stripBase(url: string, baseURL?: string): string {
  let path = url
  if (baseURL && path.startsWith(baseURL)) path = path.slice(baseURL.length)
  // 去掉 query，路由只匹配路径部分
  const q = path.indexOf('?')
  if (q >= 0) path = path.slice(0, q)
  if (!path.startsWith('/')) path = `/${path}`
  return path.replace(/\/+$/, '') || '/'
}

function parseBody(data: unknown): Record<string, unknown> {
  if (!data) return {}
  if (typeof data === 'string') {
    try {
      return JSON.parse(data) as Record<string, unknown>
    } catch {
      return {}
    }
  }
  if (typeof data === 'object') {
    // FormData 会被当成对象处理，这里简单返回空
    if (data instanceof FormData) return {}
    return data as Record<string, unknown>
  }
  return {}
}

function getToken(config: InternalAxiosRequestConfig): string | null {
  const header = config.headers?.Authorization ?? config.headers?.authorization
  if (typeof header !== 'string') return null
  const m = header.match(/^Bearer\s+(.+)$/i)
  return m?.[1] ?? null
}

/** 模拟网络延迟。加载态、骨架屏、按钮 loading 才看得到效果 */
function delay(): number {
  return 90 + Math.random() * 180
}

/* ------------------------------------------------------------
   Adapter
   ------------------------------------------------------------ */

export const mockAdapter: AxiosAdapter = async (config) => {
  const path = stripBase(config.url ?? '', config.baseURL)
  const method = (config.method ?? 'get').toUpperCase()

  await new Promise((r) => setTimeout(r, delay()))

  const makeResponse = (data: unknown): AxiosResponse => ({
    data,
    status: 200,
    statusText: 'OK',
    headers: {},
    config,
  })

  const reject = (code: number, message: string, status: number): never => {
    const body: ApiResponse<null> = { code, message, data: null }
    throw new AxiosError(
      message,
      String(status),
      config,
      null,
      {
        data: body,
        status,
        statusText: message,
        headers: new AxiosHeaders(),
        config,
      } as AxiosResponse,
    )
  }

  const matched = matchRoute(method, path)
  if (!matched) {
    return reject(1004, `Mock 未实现该接口：${method} ${path}`, 404)
  }

  const { route, params } = matched

  // ---------- 鉴权 ----------
  const token = getToken(config)
  let currentUserId: number | null = null

  if (token) {
    currentUserId = mockState.resolveToken(token)
  }

  if (route.auth && currentUserId === null) {
    return reject(1002, '未认证或登录状态已失效', 401)
  }

  if (route.admin) {
    const u = currentUserId !== null ? mockState.getUser(currentUserId) : null
    if (!u || u.role !== 'admin') {
      return reject(1003, '没有权限执行此操作', 403)
    }
  }

  const ctx: MockContext = {
    params,
    query: parseQuery(config),
    body: parseBody(config.data),
    userId: currentUserId,
    config,
  }

  try {
    const result = await route.handler(ctx)

    // 写操作后落盘，这样刷新页面状态还在。
    // 只在适配器这一个地方挂钩子，不用给每个 handler 都加一行。
    if (method !== 'GET') {
      mockState.persist()
    }

    const body: ApiResponse<unknown> = {
      code: 0,
      message: 'success',
      data: result === undefined ? null : result,
    }
    return makeResponse(body)
  } catch (e) {
    if (e instanceof MockError) {
      return reject(e.code, e.message, e.status)
    }
    // handler 内部写错了：把真实原因暴露出来，便于开发时定位
    console.error('[mock] handler 抛出了未预期的错误', route.method, route.path, e)
    return reject(1006, `Mock 内部错误：${(e as Error).message}`, 500)
  }
}
