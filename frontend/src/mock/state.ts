/* ============================================================
   Mock 可变状态
   ------------------------------------------------------------
   加购物车、下单、支付这些操作必须能改变数据，否则前端"点完没反应"，
   根本测不出交互问题。

   状态会持久化进 localStorage（见下方「持久化」一节），
   所以刷新页面不会掉登录、购物车和订单也还在。
   想清空重来，在浏览器控制台执行：

     __novaResetMock()

   ============================================================ */

import type { Address, Order, OrderItem, Product, User, UserCoupon } from '@/types'
import {
  mockAddresses,
  mockOrders,
  mockProducts,
  mockUserCoupons,
  mockUsers,
} from './data'

/* ------------------------------------------------------------
   购物车：模拟 Redis Hash
   field = product_id, value = { quantity, selected, added_at }
   ------------------------------------------------------------ */

interface CartEntry {
  quantity: number
  selected: boolean
  added_at: string
}

const cart = new Map<number, Map<number, CartEntry>>()

function cartOf(userId: number): Map<number, CartEntry> {
  let c = cart.get(userId)
  if (!c) {
    c = new Map()
    cart.set(userId, c)
  }
  return c
}

/* ------------------------------------------------------------
   令牌：模拟 JWT + Redis 白名单

   key 是 token 字符串，value 是 userId。
   故意做得和真实机制一样：refresh 时会轮换，登出后旧 token 立刻失效。
   这样前端那套「401 → 刷新 → 重放」的逻辑才能被真正验证。
   ------------------------------------------------------------ */

const accessTokens = new Map<string, number>()
const refreshTokens = new Map<string, number>()
/** 已登出但还没到期的 access token（模拟 Redis 黑名单） */
const blacklist = new Set<string>()

let tokenSeq = 0
function issueToken(kind: 'a' | 'r', userId: number): string {
  tokenSeq += 1
  // 结构上模仿 JWT 的三段式，方便你在 DevTools 里一眼区分
  return `mock.${kind}.${userId}.${tokenSeq}.${Math.random().toString(36).slice(2, 10)}`
}

/* ------------------------------------------------------------
   用户与订单的可变副本
   ------------------------------------------------------------ */

const users: Array<User & { password: string }> = mockUsers.map((u) => ({ ...u }))
const addresses: Address[] = mockAddresses.map((a) => ({ ...a }))
const userCoupons: UserCoupon[] = mockUserCoupons.map((c) => ({ ...c }))
const orders: Order[] = mockOrders.map((o) => ({ ...o }))
const products: Product[] = mockProducts.map((p) => ({ ...p }))
const deletedProductIds = new Set<number>()

let userSeq = 100
let addressSeq = 100
let orderSeq = 2000
let orderItemSeq = 90000
let userCouponSeq = 100

/* ------------------------------------------------------------
   持久化
   ------------------------------------------------------------
   一开始这些状态只放在内存里，结果是：**刷新页面就掉登录、购物车清空、
   刚下的单消失**。mock 模式是给人反复浏览和点击的，按一次 F5 就回到
   初始状态完全没法用。

   所以把可变状态序列化进 localStorage。只存 mock 数据，不碰真实的
   token 存储（那个在 api/request.ts 里，key 是 novamall.access_token）。
   ------------------------------------------------------------ */

const PERSIST_KEY = 'novamall.mock.db'
/** 改了数据结构就把它 +1，旧数据会自动作废，避免读到过期形状的 JSON */
const PERSIST_VERSION = 1

interface Persisted {
  v: number
  accessTokens: Array<[string, number]>
  refreshTokens: Array<[string, number]>
  blacklist: string[]
  cart: Array<[number, Array<[number, CartEntry]>]>
  orders: Order[]
  addresses: Address[]
  userCoupons: UserCoupon[]
  users: Array<User & { password: string }>
  products: Product[]
  deletedProductIds: number[]
  seq: {
    user: number
    address: number
    order: number
    orderItem: number
    userCoupon: number
    token: number
  }
}

function persist() {
  const data: Persisted = {
    v: PERSIST_VERSION,
    accessTokens: [...accessTokens.entries()],
    refreshTokens: [...refreshTokens.entries()],
    blacklist: [...blacklist],
    cart: [...cart.entries()].map(([uid, m]) => [uid, [...m.entries()]]),
    orders,
    addresses,
    userCoupons,
    users,
    products,
    deletedProductIds: [...deletedProductIds],
    seq: { user: userSeq, address: addressSeq, order: orderSeq, orderItem: orderItemSeq, userCoupon: userCouponSeq, token: tokenSeq },
  }
  try {
    localStorage.setItem(PERSIST_KEY, JSON.stringify(data))
  } catch {
    // 存储满了或被禁用：不影响功能，只是刷新后回到初始状态
  }
}

function hydrate() {
  let raw: string | null = null
  try {
    raw = localStorage.getItem(PERSIST_KEY)
  } catch {
    return
  }
  if (!raw) return

  try {
    const d = JSON.parse(raw) as Partial<Persisted>
    if (d.v !== PERSIST_VERSION) return

    // 逐字段判断再应用，而不是整块覆盖。
    // 这样遇到不完整的持久化数据（版本升级、被手工改过）时，
    // 缺失的部分会保留内存里的初始值，而不是被 undefined 冲掉。
    if (Array.isArray(d.accessTokens)) {
      accessTokens.clear()
      d.accessTokens.forEach(([k, v]) => accessTokens.set(k, v))
    }
    if (Array.isArray(d.refreshTokens)) {
      refreshTokens.clear()
      d.refreshTokens.forEach(([k, v]) => refreshTokens.set(k, v))
    }
    if (Array.isArray(d.blacklist)) {
      blacklist.clear()
      d.blacklist.forEach((t) => blacklist.add(t))
    }
    if (Array.isArray(d.cart)) {
      cart.clear()
      d.cart.forEach(([uid, entries]) => cart.set(uid, new Map(entries)))
    }

    if (Array.isArray(d.orders)) orders.splice(0, orders.length, ...d.orders)
    if (Array.isArray(d.addresses)) addresses.splice(0, addresses.length, ...d.addresses)
    if (Array.isArray(d.userCoupons)) userCoupons.splice(0, userCoupons.length, ...d.userCoupons)
    if (Array.isArray(d.users)) users.splice(0, users.length, ...d.users)
    if (Array.isArray(d.products)) products.splice(0, products.length, ...d.products)

    if (Array.isArray(d.deletedProductIds)) {
      deletedProductIds.clear()
      d.deletedProductIds.forEach((id) => deletedProductIds.add(id))
    }

    if (d.seq) {
      userSeq = d.seq.user ?? userSeq
      addressSeq = d.seq.address ?? addressSeq
      orderSeq = d.seq.order ?? orderSeq
      orderItemSeq = d.seq.orderItem ?? orderItemSeq
      userCouponSeq = d.seq.userCoupon ?? userCouponSeq
      tokenSeq = d.seq.token ?? tokenSeq
    }
  } catch {
    // 数据损坏就当没有，直接用内存里的初始值
  }
}

/** 清空 mock 数据，回到初始状态。调试用：window.__novaResetMock() */
export function resetMockState() {
  try {
    localStorage.removeItem(PERSIST_KEY)
  } catch {
    /* ignore */
  }
  location.reload()
}

declare global {
  interface Window {
    __novaResetMock?: () => void
  }
}
if (typeof window !== 'undefined') {
  window.__novaResetMock = resetMockState
}

/* ------------------------------------------------------------
   导出
   ------------------------------------------------------------ */

export const mockState = {
  persist,
  /* ---------- 商品 ---------- */
  products,
  deletedProductIds,

  getProduct(id: number): Product | undefined {
    return products.find((p) => p.id === id)
  },

  /** 后台列表要能看到下架和软删除的，前台列表则要过滤掉 */
  visibleProducts(): Product[] {
    return products.filter((p) => p.status === 1 && !deletedProductIds.has(p.id))
  },

  /* ---------- 用户 ---------- */
  users,

  getUser(id: number): (User & { password: string }) | undefined {
    return users.find((u) => u.id === id)
  },

  findByUsername(username: string) {
    return users.find((u) => u.username === username)
  },

  createUser(username: string, email: string, nickname?: string) {
    userSeq += 1
    const u: User & { password: string } = {
      id: userSeq,
      username,
      password: '',
      email,
      nickname: nickname || username,
      avatar: null,
      role: 'user',
      status: 1,
      created_at: new Date().toISOString().replace('.000Z', 'Z'),
    }
    users.push(u)
    return u
  },

  /* ---------- 令牌 ---------- */
  issue(userId: number) {
    const access = issueToken('a', userId)
    const refresh = issueToken('r', userId)
    accessTokens.set(access, userId)
    refreshTokens.set(refresh, userId)
    return { access, refresh }
  },

  /** 返回 token 对应的 userId；无效/已登出则返回 null */
  resolveToken(token: string): number | null {
    if (blacklist.has(token)) return null
    return accessTokens.get(token) ?? null
  },

  resolveRefresh(token: string): number | null {
    return refreshTokens.get(token) ?? null
  },

  /**
   * 刷新：轮换 refresh token。
   * 旧的立刻作废 —— 前端的刷新队列逻辑如果写错了（并发多次刷新），
   * 在这里就会暴露成「莫名其妙掉登录」。
   */
  rotateRefresh(oldRefresh: string) {
    const userId = refreshTokens.get(oldRefresh)
    if (userId === undefined) return null
    refreshTokens.delete(oldRefresh)
    return mockState.issue(userId)
  },

  logout(token: string, refresh?: string) {
    blacklist.add(token)
    accessTokens.delete(token)
    if (refresh) refreshTokens.delete(refresh)
  },

  /* ---------- 购物车 ---------- */
  cart: cartOf,

  /* ---------- 地址 ---------- */
  addresses,

  addressesOf(userId: number): Address[] {
    void userId
    // mock 里只有张三（id=2，与 seed.sql 一致）有地址，其余用户给空列表
    return userId === 2 ? addresses : []
  },

  createAddress(userId: number, payload: Omit<Address, 'id'>): Address {
    void userId
    addressSeq += 1
    const a: Address = { ...payload, id: addressSeq }
    if (a.is_default) addresses.forEach((x) => (x.is_default = 0))
    addresses.push(a)
    return a
  },

  /* ---------- 优惠券 ---------- */
  userCoupons,

  couponsOf(userId: number): UserCoupon[] {
    void userId
    return userCoupons
  },

  /* ---------- 订单 ---------- */
  orders,

  ordersOf(userId: number): Order[] {
    void userId
    return orders
  },

  createOrder(
    userId: number,
    entries: Array<{ product: Product; quantity: number }>,
    address: Address,
    amount: { total: string; discount: string; freight: string; pay: string },
    couponId: number | null,
    remark: string,
  ): Order {
    void userId
    orderSeq += 1
    const now = new Date()
    const stamp = now.toISOString().replace(/[-:TZ.]/g, '').slice(0, 14)
    const orderNo = `NM${stamp}${String(userId).padStart(4, '0')}${String(orderSeq).slice(-4)}`

    const items: OrderItem[] = entries.map((e) => {
      orderItemSeq += 1
      return {
        id: orderItemSeq,
        product_id: e.product.id,
        // ★ 快照：商品之后改名改价都不影响这张订单
        product_name: e.product.name,
        product_image: e.product.main_image,
        price: e.product.price,
        quantity: e.quantity,
        subtotal: (Number(e.product.price) * e.quantity).toFixed(2),
      }
    })

    const expires = new Date(now.getTime() + 30 * 60 * 1000)

    const order: Order = {
      id: orderSeq,
      order_no: orderNo,
      status: 'pending',
      user_id: userId,
      username: mockState.getUser(userId)?.username ?? '',
      total_amount: amount.total,
      discount_amount: amount.discount,
      freight_amount: amount.freight,
      pay_amount: amount.pay,
      remark: remark || null,
      address_snapshot: {
        receiver_name: address.receiver_name,
        receiver_phone: address.receiver_phone,
        province: address.province,
        city: address.city,
        district: address.district,
        detail: address.detail,
      },
      items,
      paid_at: null,
      shipped_at: null,
      finished_at: null,
      canceled_at: null,
      cancel_reason: null,
      created_at: now.toISOString().replace('.000Z', 'Z'),
      expires_at: expires.toISOString().replace('.000Z', 'Z'),
    }

    orders.unshift(order)

    // 扣减库存、增加销量 —— 让并发测试脚本在前端 mock 上也能看到数字变化
    for (const e of entries) {
      const p = products.find((x) => x.id === e.product.id)
      if (p) {
        p.stock = Math.max(0, p.stock - e.quantity)
        p.sales += e.quantity
      }
    }

    // 核销优惠券
    if (couponId !== null) {
      const uc = userCoupons.find((c) => c.id === couponId)
      if (uc) {
        uc.status = 'used'
        uc.order_id = order.id
        uc.used_at = order.created_at
      }
    }

    return order
  },

  cancelOrder(order: Order, reason: string) {
    if (order.status !== 'pending') return
    order.status = 'canceled'
    order.canceled_at = new Date().toISOString().replace('.000Z', 'Z')
    order.cancel_reason = reason

    // 回滚库存
    for (const it of order.items) {
      const p = products.find((x) => x.id === it.product_id)
      if (p) {
        p.stock += it.quantity
        p.sales = Math.max(0, p.sales - it.quantity)
      }
    }

    // 退回优惠券
    userCoupons
      .filter((c) => c.order_id === order.id)
      .forEach((c) => {
        c.status = 'unused'
        c.order_id = null
        c.used_at = null
      })
  },

  addUserCoupon(couponId: number, expiredAt: string): UserCoupon {
    userCouponSeq += 1
    return {
      id: userCouponSeq,
      coupon_id: couponId,
      status: 'unused',
      order_id: null,
      received_at: new Date().toISOString().replace('.000Z', 'Z'),
      used_at: null,
      expired_at: expiredAt,
      coupon: undefined as never,
    }
  },
}

export type MockState = typeof mockState

// 模块加载时恢复上次的状态。
// 放在文件末尾是因为它依赖上面所有已声明的变量。
hydrate()
