/* ============================================================
   Mock 路由表
   ------------------------------------------------------------
   每个条目的 handler 返回「业务数据本身」。
   外层 { code, message, data } 的包装、错误处理、鉴权
   都由 src/mock/index.ts 的 adapter 统一做，这里只关心业务。

   ⚠️ 路由匹配是【按声明顺序】的，和 FastAPI 一样。
      /products/hot 必须在 /products/:id 之前，否则 "hot" 会被
      当成 id。真实后端也有这个坑，见 docs/05-API接口文档/M1。
   ============================================================ */

import type { InternalAxiosRequestConfig } from 'axios'
import type {
  Category,
  CategoryFlat,
  Coupon,
  Order,
  Paginated,
  Product,
  ProductDetail,
  SeckillDetail,
  User,
  UserCoupon,
} from '@/types'
import {
  MAX_PASSWORD_BYTES,
  MAX_PASSWORD_CN_CHARS,
  MIN_PASSWORD_LENGTH,
  utf8ByteLength,
} from '@/utils/validate'
import {
  addMinutes,
  categoryFlatById,
  getMockProductDetail,
  getMockReviews,
  hashCode,
  mockCategories,
  mockCoupons,
  mockSeckill,
} from './data'
import { mockState } from './state'
import { fail } from './errors'

/* ------------------------------------------------------------
   Context
   ------------------------------------------------------------ */

export interface MockContext {
  params: Record<string, string>
  query: Record<string, string>
  body: Record<string, unknown>
  /** 当前登录用户 id；未登录为 null */
  userId: number | null
  config: InternalAxiosRequestConfig
}

export interface MockRoute {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  path: string
  /** 需要登录 */
  auth?: boolean
  /** 需要 admin 角色 */
  admin?: boolean
  handler: (ctx: MockContext) => unknown | Promise<unknown>
}

/* ------------------------------------------------------------
   小工具
   ------------------------------------------------------------ */

const num = (v: string | undefined, fallback: number): number => {
  const n = Number(v)
  return Number.isFinite(n) ? n : fallback
}

function paginate<T>(items: T[], page: number, size: number): Paginated<T> {
  const total = items.length
  const pages = total > 0 ? Math.ceil(total / size) : 0
  const start = (page - 1) * size
  return { items: items.slice(start, start + size), total, page, size, pages }
}

function pageParams(ctx: MockContext): { page: number; size: number } {
  const page = Math.max(1, num(ctx.query.page, 1))
  const size = Math.min(100, Math.max(1, num(ctx.query.size, 20)))
  return { page, size }
}

/** 剥掉不能给前端看的字段 */
function publicUser(u: User & { password?: string }): User {
  const { password: _pw, ...rest } = u
  void _pw
  return rest
}

const nowIso = () => new Date().toISOString().replace('.000Z', 'Z')

/** 分类树（前台只要启用的） */
function categoryTree(): Category[] {
  const build = (nodes: CategoryFlat[]): Category[] =>
    nodes
      .filter((n) => n.is_active === 1)
      .sort((a, b) => b.sort_order - a.sort_order)
      .map((n) => ({
        id: n.id,
        name: n.name,
        icon: n.icon,
        sort_order: n.sort_order,
        children: build(n.children ?? []),
      }))
  return build(mockCategories)
}

/** 商品列表的通用过滤 + 排序 */
function filterProducts(
  list: Product[],
  q: {
    category_id?: string
    keyword?: string
    min_price?: string
    max_price?: string
    sort?: string
  },
): Product[] {
  let out = list

  if (q.category_id) {
    const cid = num(q.category_id, 0)
    const node = categoryFlatById.get(cid)
    // 传顶级分类时要包含它下面所有子分类的商品
    const ids = node?.children?.length ? [cid, ...node.children.map((c) => c.id)] : [cid]
    out = out.filter((p) => ids.includes(p.category_id))
  }

  if (q.keyword) {
    const kw = q.keyword.toLowerCase()
    out = out.filter(
      (p) => p.name.toLowerCase().includes(kw) || (p.subtitle ?? '').toLowerCase().includes(kw),
    )
  }

  if (q.min_price) {
    const min = Number(q.min_price)
    if (Number.isFinite(min)) out = out.filter((p) => Number(p.price) >= min)
  }
  if (q.max_price) {
    const max = Number(q.max_price)
    if (Number.isFinite(max)) out = out.filter((p) => Number(p.price) <= max)
  }

  // 每种排序都带 id 作为最后的排序键，保证分页顺序稳定
  const byId = (a: Product, b: Product) => b.id - a.id
  switch (q.sort) {
    case 'price_asc':
      out = [...out].sort((a, b) => Number(a.price) - Number(b.price) || byId(a, b))
      break
    case 'price_desc':
      out = [...out].sort((a, b) => Number(b.price) - Number(a.price) || byId(a, b))
      break
    case 'newest':
      out = [...out].sort(byId)
      break
    case 'sales_desc':
    case 'default':
    default:
      out = [...out].sort((a, b) => b.sales - a.sales || byId(a, b))
      break
  }

  return out
}

/** 计算一张券对给定金额能减多少。全用整数分运算，避免浮点误差 */
function couponDiscount(uc: UserCoupon, amountYuan: number): number {
  const c = uc.coupon
  const amountCents = Math.round(amountYuan * 100)
  const thresholdCents = Math.round(Number(c.threshold) * 100)

  if (amountCents < thresholdCents) return 0

  if (c.type === 'full_reduction') {
    return Math.round(Number(c.amount ?? 0) * 100)
  }

  // 折扣券：(1 - 折扣率) × 金额，再按 max_discount 封顶
  const rate = Number(c.discount ?? 1)
  let off = Math.round(amountCents * (1 - rate))
  if (c.max_discount) {
    off = Math.min(off, Math.round(Number(c.max_discount) * 100))
  }
  return off
}

/** 把 user_coupons 里的 coupon 引用补齐（state 里存的是浅拷贝） */
function hydrateUserCoupon(uc: UserCoupon): UserCoupon {
  const c = mockCoupons.find((x) => x.id === uc.coupon_id)!
  return { ...uc, coupon: { ...c, received: true } }
}

/* ------------------------------------------------------------
   路由
   ------------------------------------------------------------ */

export const routes: MockRoute[] = [
  /* ==========================================================
     认证
     ========================================================== */

  {
    method: 'POST',
    path: '/auth/register',
    handler: (ctx) => {
      const username = String(ctx.body.username ?? '').trim()
      const email = String(ctx.body.email ?? '').trim()
      const password = String(ctx.body.password ?? '')
      const confirm = String(ctx.body.confirm_password ?? '')

      if (username.length < 3) fail(1001, '用户名至少 3 个字符')
      // 密码按【字节】校验，跟后端 bcrypt 的 72 字节上限一致
      if (password.length < MIN_PASSWORD_LENGTH)
        fail(1001, `密码至少 ${MIN_PASSWORD_LENGTH} 位`)
      if (utf8ByteLength(password) > MAX_PASSWORD_BYTES)
        fail(1001, `密码过长（最多 ${MAX_PASSWORD_BYTES} 字节，中文约 ${MAX_PASSWORD_CN_CHARS} 个字）`)
      if (password !== confirm) fail(1001, '两次输入的密码不一致')
      if (mockState.findByUsername(username)) fail(2001, '用户名已存在')
      if (mockState.users.some((u) => u.email === email)) fail(2002, '邮箱已被注册')

      const u = mockState.createUser(
        username,
        email,
        ctx.body.nickname ? String(ctx.body.nickname) : undefined,
      )
      u.password = password
      return publicUser(u)
    },
  },

  {
    method: 'POST',
    path: '/auth/login',
    handler: (ctx) => {
      const username = String(ctx.body.username ?? '')
      const password = String(ctx.body.password ?? '')

      const u = mockState.findByUsername(username)
      // 故意不区分「用户不存在」和「密码错误」，防止用户名枚举
      if (!u || u.password !== password) fail(2003, '用户名或密码错误')
      if (u.status === 0) fail(2004, '账号已被禁用', 403)

      const tokens = mockState.issue(u.id)
      u.last_login_at = nowIso()

      return {
        access_token: tokens.access,
        refresh_token: tokens.refresh,
        token_type: 'bearer',
        expires_in: 1800,
        user: publicUser(u),
      }
    },
  },

  {
    method: 'POST',
    path: '/auth/refresh',
    handler: (ctx) => {
      const rt = String(ctx.body.refresh_token ?? '')
      const rotated = mockState.rotateRefresh(rt)
      if (!rotated) fail(2009, '登录状态已失效，请重新登录', 401)
      return {
        access_token: rotated.access,
        refresh_token: rotated.refresh,
        token_type: 'bearer',
        expires_in: 1800,
      }
    },
  },

  {
    method: 'POST',
    path: '/auth/logout',
    auth: true,
    handler: (ctx) => {
      const header = ctx.config.headers?.Authorization
      const token = typeof header === 'string' ? header.replace(/^Bearer\s+/i, '') : ''
      mockState.logout(token, ctx.body.refresh_token ? String(ctx.body.refresh_token) : undefined)
      return null
    },
  },

  {
    method: 'GET',
    path: '/auth/me',
    auth: true,
    handler: (ctx) => publicUser(mockState.getUser(ctx.userId!)!),
  },

  /* ==========================================================
     用户资料 / 地址
     ========================================================== */

  {
    method: 'GET',
    path: '/users/profile',
    auth: true,
    handler: (ctx) => publicUser(mockState.getUser(ctx.userId!)!),
  },

  {
    method: 'PUT',
    path: '/users/profile',
    auth: true,
    handler: (ctx) => {
      const u = mockState.getUser(ctx.userId!)!
      if (ctx.body.nickname !== undefined) u.nickname = String(ctx.body.nickname)
      if (ctx.body.email !== undefined) u.email = String(ctx.body.email)
      if (ctx.body.avatar !== undefined) u.avatar = String(ctx.body.avatar)
      return publicUser(u)
    },
  },

  {
    method: 'GET',
    path: '/users/addresses',
    auth: true,
    handler: (ctx) => mockState.addressesOf(ctx.userId!),
  },

  {
    method: 'POST',
    path: '/users/addresses',
    auth: true,
    handler: (ctx) => {
      const b = ctx.body
      return mockState.createAddress(ctx.userId!, {
        receiver_name: String(b.receiver_name ?? ''),
        receiver_phone: String(b.receiver_phone ?? ''),
        province: String(b.province ?? ''),
        city: String(b.city ?? ''),
        district: String(b.district ?? ''),
        detail: String(b.detail ?? ''),
        postal_code: b.postal_code ? String(b.postal_code) : null,
        is_default: Number(b.is_default ?? 0),
      })
    },
  },

  {
    method: 'PUT',
    path: '/users/addresses/:id',
    auth: true,
    handler: (ctx) => {
      const list = mockState.addressesOf(ctx.userId!)
      const a = list.find((x) => x.id === num(ctx.params.id, 0))
      if (!a) fail(4005, '收货地址不存在', 404)
      const b = ctx.body
      if (b.is_default) list.forEach((x) => (x.is_default = 0))
      Object.assign(a, {
        receiver_name: b.receiver_name !== undefined ? String(b.receiver_name) : a.receiver_name,
        receiver_phone:
          b.receiver_phone !== undefined ? String(b.receiver_phone) : a.receiver_phone,
        province: b.province !== undefined ? String(b.province) : a.province,
        city: b.city !== undefined ? String(b.city) : a.city,
        district: b.district !== undefined ? String(b.district) : a.district,
        detail: b.detail !== undefined ? String(b.detail) : a.detail,
        postal_code: b.postal_code !== undefined ? String(b.postal_code) : a.postal_code,
        is_default: b.is_default !== undefined ? Number(b.is_default) : a.is_default,
      })
      return a
    },
  },

  {
    method: 'DELETE',
    path: '/users/addresses/:id',
    auth: true,
    handler: (ctx) => {
      const list = mockState.addressesOf(ctx.userId!)
      const idx = list.findIndex((x) => x.id === num(ctx.params.id, 0))
      if (idx < 0) fail(4005, '收货地址不存在', 404)
      list.splice(idx, 1)
      return null
    },
  },

  /* ==========================================================
     分类
     ========================================================== */

  { method: 'GET', path: '/categories', handler: () => categoryTree() },

  /* ==========================================================
     商品
     ⚠️ /products/hot 必须排在下一条 /products/:id 之前
     ========================================================== */

  {
    method: 'GET',
    path: '/products/hot',
    handler: (ctx) => {
      const limit = Math.min(50, Math.max(1, num(ctx.query.limit, 10)))
      return [...mockState.visibleProducts()]
        .sort((a, b) => b.sales - a.sales)
        .slice(0, limit)
    },
  },

  {
    method: 'GET',
    path: '/products',
    handler: (ctx) => {
      const { page, size } = pageParams(ctx)
      const filtered = filterProducts(mockState.visibleProducts(), ctx.query)
      return paginate(filtered, page, size)
    },
  },

  {
    method: 'GET',
    path: '/products/:id/reviews',
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const { page, size } = pageParams(ctx)
      const all = getMockReviews(id)

      const distribution = [0, 0, 0, 0, 0]
      all.forEach((r) => (distribution[r.rating - 1] += 1))
      const average = all.length
        ? (all.reduce((s, r) => s + r.rating, 0) / all.length).toFixed(1)
        : '0.0'

      return {
        ...paginate(all, page, size),
        stats: { average, total: all.length, distribution },
      }
    },
  },

  {
    method: 'GET',
    path: '/products/:id',
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const p = mockState.getProduct(id)
      if (!p || mockState.deletedProductIds.has(id)) fail(3001, '商品不存在', 404)
      if (p.status === 0) fail(3002, '该商品已下架')
      return getMockProductDetail(id) as ProductDetail
    },
  },

  /* ==========================================================
     购物车
     ========================================================== */

  {
    method: 'GET',
    path: '/cart',
    auth: true,
    handler: (ctx) => buildCartView(ctx.userId!),
  },

  {
    method: 'POST',
    path: '/cart/items',
    auth: true,
    handler: (ctx) => {
      const pid = Number(ctx.body.product_id)
      const qty = Math.max(1, Math.min(99, Number(ctx.body.quantity ?? 1)))
      const p = mockState.getProduct(pid)
      if (!p || mockState.deletedProductIds.has(pid)) fail(3001, '商品不存在', 404)
      if (p.status === 0) fail(3002, '该商品已下架')
      if (p.stock <= 0) fail(3003, '库存不足')

      const c = mockState.cart(ctx.userId!)
      const exist = c.get(pid)
      const next = (exist?.quantity ?? 0) + qty
      if (next > p.stock) fail(3003, `库存不足，当前仅剩 ${p.stock} 件`)

      c.set(pid, {
        quantity: next,
        selected: exist?.selected ?? true,
        added_at: exist?.added_at ?? nowIso(),
      })
      return buildCartView(ctx.userId!)
    },
  },

  {
    method: 'PUT',
    path: '/cart/items/:product_id',
    auth: true,
    handler: (ctx) => {
      const pid = num(ctx.params.product_id, 0)
      const c = mockState.cart(ctx.userId!)
      const cur = c.get(pid)
      if (!cur) fail(4003, '购物车中没有该商品')

      if (ctx.body.quantity !== undefined) {
        const q = Math.max(1, Math.min(99, Number(ctx.body.quantity)))
        const p = mockState.getProduct(pid)
        if (p && q > p.stock) fail(3003, `库存不足，当前仅剩 ${p.stock} 件`)
        cur.quantity = q
      }
      if (ctx.body.selected !== undefined) cur.selected = Boolean(ctx.body.selected)

      c.set(pid, cur)
      return buildCartView(ctx.userId!)
    },
  },

  {
    method: 'DELETE',
    path: '/cart/items/:product_id',
    auth: true,
    handler: (ctx) => {
      mockState.cart(ctx.userId!).delete(num(ctx.params.product_id, 0))
      return buildCartView(ctx.userId!)
    },
  },

  {
    method: 'DELETE',
    path: '/cart',
    auth: true,
    handler: (ctx) => {
      mockState.cart(ctx.userId!).clear()
      return buildCartView(ctx.userId!)
    },
  },

  {
    method: 'PUT',
    path: '/cart/select-all',
    auth: true,
    handler: (ctx) => {
      const selected = Boolean(ctx.body.selected)
      mockState.cart(ctx.userId!).forEach((v) => (v.selected = selected))
      return buildCartView(ctx.userId!)
    },
  },

  /* ==========================================================
     订单
     ========================================================== */

  {
    method: 'POST',
    path: '/orders/preview',
    auth: true,
    handler: (ctx) => buildOrderPreview(ctx),
  },

  {
    method: 'POST',
    path: '/orders',
    auth: true,
    handler: (ctx) => {
      const preview = buildOrderPreview(ctx)
      const ids = (ctx.body.cart_item_ids as number[] | undefined) ?? []
      const entries = ids
        .map((pid) => {
          const e = mockState.cart(ctx.userId!).get(Number(pid))
          const p = mockState.getProduct(Number(pid))
          return e && p ? { product: p, quantity: e.quantity } : null
        })
        .filter((x): x is { product: Product; quantity: number } => x !== null)

      const addressId = Number(ctx.body.address_id)
      const address =
        mockState.addressesOf(ctx.userId!).find((a) => a.id === addressId) ??
        mockState.addressesOf(ctx.userId!)[0]
      if (!address) fail(4005, '收货地址不存在', 404)

      const order = mockState.createOrder(
        ctx.userId!,
        entries,
        address,
        {
          total: preview.total_amount,
          discount: preview.discount_amount,
          freight: preview.freight_amount,
          pay: preview.pay_amount,
        },
        preview.coupon_id,
        String(ctx.body.remark ?? ''),
      )

      // 下单成功后把这些商品从购物车移除
      ids.forEach((pid) => mockState.cart(ctx.userId!).delete(Number(pid)))

      return order
    },
  },

  {
    method: 'GET',
    path: '/orders',
    auth: true,
    handler: (ctx) => {
      const { page, size } = pageParams(ctx)
      let list = [...mockState.ordersOf(ctx.userId!)]
      if (ctx.query.status) list = list.filter((o) => o.status === ctx.query.status)
      list.sort((a, b) => (a.created_at < b.created_at ? 1 : -1))
      return paginate(list, page, size)
    },
  },

  {
    method: 'GET',
    path: '/orders/:order_no',
    auth: true,
    handler: (ctx) => findOrder(ctx),
  },

  {
    method: 'POST',
    path: '/orders/:order_no/pay',
    auth: true,
    handler: (ctx) => {
      const o = findOrder(ctx)
      if (o.status !== 'pending') fail(4002, '订单当前状态不支持支付')
      o.status = 'paid'
      o.paid_at = nowIso()
      o.expires_at = null
      return o
    },
  },

  {
    method: 'POST',
    path: '/orders/:order_no/cancel',
    auth: true,
    handler: (ctx) => {
      const o = findOrder(ctx)
      // 取消做成幂等的：重复取消仍返回成功，但不重复回滚库存
      if (o.status === 'canceled') return o
      if (o.status !== 'pending') fail(4002, '只有待支付的订单可以取消')
      mockState.cancelOrder(o, String(ctx.body.reason ?? '用户主动取消'))
      return o
    },
  },

  {
    method: 'POST',
    path: '/orders/:order_no/confirm',
    auth: true,
    handler: (ctx) => {
      const o = findOrder(ctx)
      if (o.status !== 'shipped') fail(4002, '只有已发货的订单可以确认收货')
      o.status = 'finished'
      o.finished_at = nowIso()
      return o
    },
  },

  /* ==========================================================
     优惠券
     ⚠️ /coupons/mine 和 /coupons/available 必须排在
        /coupons/:coupon_id/receive 之前，避免路径歧义
     ========================================================== */

  {
    method: 'GET',
    path: '/coupons/mine',
    auth: true,
    handler: (ctx) => {
      let list = mockState.couponsOf(ctx.userId!).map(hydrateUserCoupon)
      if (ctx.query.status) list = list.filter((c) => c.status === ctx.query.status)
      return list
    },
  },

  {
    method: 'GET',
    path: '/coupons/available',
    auth: true,
    handler: (ctx) => {
      const amount = Number(ctx.query.amount ?? 0)
      const usable = mockState
        .couponsOf(ctx.userId!)
        .map(hydrateUserCoupon)
        .filter((c) => c.status === 'unused' && couponDiscount(c, amount) > 0)
        .sort((a, b) => couponDiscount(b, amount) - couponDiscount(a, amount))

      return {
        amount: amount.toFixed(2),
        coupons: usable,
        best_coupon_id: usable[0]?.id ?? null,
      }
    },
  },

  {
    method: 'GET',
    path: '/coupons',
    handler: (ctx) => {
      const mine = ctx.userId
        ? new Set(mockState.couponsOf(ctx.userId).map((c) => c.coupon_id))
        : new Set<number>()
      // 已过期的券不在领券中心展示
      const now = Date.now()
      return mockCoupons
        .filter((c) => c.is_active === 1 && new Date(c.end_at).getTime() > now)
        .map((c) => ({ ...c, received: mine.has(c.id) }))
    },
  },

  {
    method: 'POST',
    path: '/coupons/:coupon_id/receive',
    auth: true,
    handler: (ctx) => {
      const cid = num(ctx.params.coupon_id, 0)
      const coupon = mockCoupons.find((c) => c.id === cid)
      if (!coupon) fail(5001, '优惠券不存在', 404)

      const now = Date.now()
      if (now < new Date(coupon.start_at).getTime() || now > new Date(coupon.end_at).getTime()) {
        fail(5003, '优惠券不在有效期内')
      }
      if (coupon.received_count >= coupon.total_count) fail(5002, '优惠券已领完')

      const mine = mockState.couponsOf(ctx.userId!).filter((c) => c.coupon_id === cid)
      if (mine.length >= coupon.per_user_limit) fail(5004, '已超过每人限领数量')

      const created = mockState.addUserCoupon(cid, coupon.end_at)
      coupon.received_count += 1
      return hydrateUserCoupon(created)
    },
  },

  /* ==========================================================
     秒杀
     ========================================================== */

  {
    method: 'GET',
    path: '/seckill/activities',
    handler: () =>
      mockSeckill.map((s) => ({
        ...s,
        product: mockState.getProduct(s.product_id) ?? null,
      })),
  },

  {
    method: 'GET',
    path: '/seckill/activities/:id',
    auth: false,
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const s = mockSeckill.find((x) => x.id === id)
      if (!s) fail(6001, '秒杀活动不存在', 404)
      const detail: SeckillDetail = {
        ...s,
        product: mockState.getProduct(s.product_id) ?? null,
        server_time: nowIso(),
      }
      return detail
    },
  },

  {
    method: 'POST',
    path: '/seckill/activities/:id/order',
    auth: true,
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const s = mockSeckill.find((x) => x.id === id)
      if (!s) fail(6001, '秒杀活动不存在', 404)

      const now = Date.now()
      if (now < new Date(s.start_at).getTime()) fail(6002, '秒杀尚未开始')
      if (now > new Date(s.end_at).getTime()) fail(6003, '秒杀已结束')
      if (s.remaining_stock <= 0) fail(6004, '已售罄')

      s.remaining_stock -= 1
      s.sold_count += 1

      return {
        activity_id: s.id,
        status: 'queued',
        message: '抢购成功，订单正在生成中',
        order_no: null,
      }
    },
  },

  /* ==========================================================
     评价
     ========================================================== */

  {
    method: 'POST',
    path: '/reviews',
    auth: true,
    handler: (ctx) => {
      const orderId = Number(ctx.body.order_id)
      const o = mockState.orders.find((x) => x.id === orderId)
      if (!o) fail(4001, '订单不存在', 404)
      if (o.status !== 'finished') fail(4002, '只有已完成的订单可以评价')
      return {
        id: hashCode(`${orderId}-${ctx.body.product_id}`) % 100000,
        user_id: ctx.userId!,
        username: mockState.getUser(ctx.userId!)?.username ?? '',
        user_avatar: null,
        product_id: Number(ctx.body.product_id),
        rating: Number(ctx.body.rating ?? 5),
        content: ctx.body.content ? String(ctx.body.content) : null,
        images: [],
        is_anonymous: Number(ctx.body.is_anonymous ?? 0),
        created_at: nowIso(),
      }
    },
  },

  /* ==========================================================
     文件上传
     ========================================================== */

  {
    method: 'POST',
    path: '/files/upload',
    auth: true,
    handler: () => ({
      // mock 不真的存文件，返回一张占位图让前端能显示出来
      url: `https://picsum.photos/seed/nova-upload-${Date.now()}/600/600`,
      filename: `mock-${Date.now()}.jpg`,
      size: 102400,
    }),
  },

  /* ==========================================================
     后台管理
     ========================================================== */

  {
    method: 'GET',
    path: '/admin/dashboard/stats',
    admin: true,
    handler: () => {
      const offset = 8 * 60 * 60 * 1000
      const nowCn = new Date(Date.now() + offset)
      const todayStart = Date.UTC(
        nowCn.getUTCFullYear(),
        nowCn.getUTCMonth(),
        nowCn.getUTCDate(),
      ) - offset
      const tomorrowStart = todayStart + 24 * 60 * 60 * 1000
      const todayOrders = mockState.orders.filter((o) => {
        const createdAt = Date.parse(o.created_at)
        return createdAt >= todayStart && createdAt < tomorrowStart
      })
      const sales = todayOrders
        .filter((o) => ['paid', 'shipped', 'finished'].includes(o.status))
        .reduce((s, o) => s + Number(o.pay_amount), 0)

      return {
        today_order_count: todayOrders.length,
        today_sales_amount: sales.toFixed(2),
        total_user_count: mockState.users.length,
        total_product_count: mockState.products.filter(
          (p) => !mockState.deletedProductIds.has(p.id),
        ).length,
        pending_ship_count: mockState.orders.filter((o) => o.status === 'paid').length,
        pending_payment_count: mockState.orders.filter((o) => o.status === 'pending').length,
        hot_products: [...mockState.visibleProducts()]
          .sort((a, b) => b.sales - a.sales)
          .slice(0, 5)
          .map((p) => ({
            product_id: p.id,
            name: p.name,
            main_image: p.main_image,
            sales: p.sales,
          })),
      }
    },
  },

  {
    method: 'GET',
    path: '/admin/products',
    admin: true,
    handler: (ctx) => {
      const { page, size } = pageParams(ctx)
      // 后台要能看到下架和软删除的，所以不走 visibleProducts()
      let list = [...mockState.products]
      if (ctx.query.status !== undefined) {
        list = list.filter((p) => String(p.status) === ctx.query.status)
      }
      if (ctx.query.category_id) {
        list = list.filter((p) => String(p.category_id) === ctx.query.category_id)
      }
      if (ctx.query.keyword) {
        const kw = ctx.query.keyword.toLowerCase()
        list = list.filter((p) => p.name.toLowerCase().includes(kw))
      }
      list.sort((a, b) => b.id - a.id)
      return paginate(
        list.map((p) => ({ ...p, is_deleted: mockState.deletedProductIds.has(p.id) ? 1 : 0 })),
        page,
        size,
      )
    },
  },

  {
    method: 'GET',
    path: '/admin/products/:id',
    admin: true,
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const p = mockState.getProduct(id)
      if (!p) fail(3001, '商品不存在', 404)
      const detail = getMockProductDetail(id)
      return {
        ...p,
        description: detail?.description ?? null,
        unit: detail?.unit ?? '件',
        category_name: categoryFlatById.get(p.category_id)?.name ?? '未分类',
        images: detail?.images ?? [],
        created_at: detail?.created_at ?? nowIso(),
        is_deleted: mockState.deletedProductIds.has(id) ? 1 : 0,
      }
    },
  },

  {
    method: 'POST',
    path: '/admin/products',
    admin: true,
    handler: (ctx) => {
      const nextId = Math.max(...mockState.products.map((p) => p.id)) + 1
      const p: Product = {
        id: nextId,
        name: String(ctx.body.name ?? ''),
        subtitle: ctx.body.subtitle ? String(ctx.body.subtitle) : null,
        main_image: ctx.body.main_image
          ? String(ctx.body.main_image)
          : `https://picsum.photos/seed/nova-${nextId}/600/600`,
        price: String(ctx.body.price ?? '0.00'),
        original_price: ctx.body.original_price ? String(ctx.body.original_price) : null,
        stock: Number(ctx.body.stock ?? 0),
        sales: 0,
        category_id: Number(ctx.body.category_id ?? 0),
        status: Number(ctx.body.status ?? 1),
      }
      mockState.products.unshift(p)
      return p
    },
  },

  {
    method: 'PUT',
    path: '/admin/products/:id/status',
    admin: true,
    handler: (ctx) => {
      const p = mockState.getProduct(num(ctx.params.id, 0))
      if (!p) fail(3001, '商品不存在', 404)
      p.status = Number(ctx.body.status ?? 1)
      return p
    },
  },

  {
    method: 'PUT',
    path: '/admin/products/:id',
    admin: true,
    handler: (ctx) => {
      const p = mockState.getProduct(num(ctx.params.id, 0))
      if (!p) fail(3001, '商品不存在', 404)
      const b = ctx.body
      if (b.name !== undefined) p.name = String(b.name)
      if (b.subtitle !== undefined) p.subtitle = String(b.subtitle)
      if (b.main_image !== undefined) p.main_image = String(b.main_image)
      if (b.price !== undefined) p.price = String(b.price)
      if (b.original_price !== undefined) p.original_price = String(b.original_price)
      if (b.stock !== undefined) p.stock = Number(b.stock)
      if (b.category_id !== undefined) p.category_id = Number(b.category_id)
      if (b.status !== undefined) p.status = Number(b.status)
      return p
    },
  },

  {
    method: 'DELETE',
    path: '/admin/products/:id',
    admin: true,
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      if (!mockState.getProduct(id)) fail(3001, '商品不存在', 404)
      mockState.deletedProductIds.add(id)
      return null
    },
  },

  {
    method: 'GET',
    path: '/admin/orders',
    admin: true,
    handler: (ctx) => {
      const { page, size } = pageParams(ctx)
      let list = [...mockState.orders]
      if (ctx.query.status) list = list.filter((o) => o.status === ctx.query.status)
      if (ctx.query.order_no) list = list.filter((o) => o.order_no.includes(ctx.query.order_no))
      list.sort((a, b) => (a.created_at < b.created_at ? 1 : -1))
      return paginate(list, page, size)
    },
  },

  {
    method: 'PUT',
    path: '/admin/orders/:order_no/ship',
    admin: true,
    handler: (ctx) => {
      const o = mockState.orders.find((x) => x.order_no === ctx.params.order_no)
      if (!o) fail(4001, '订单不存在', 404)
      if (o.status !== 'paid') fail(4002, '只有已支付的订单可以发货')
      o.status = 'shipped'
      o.shipped_at = nowIso()
      return o
    },
  },

  {
    method: 'GET',
    path: '/admin/categories',
    admin: true,
    handler: () => JSON.parse(JSON.stringify(mockCategories)) as CategoryFlat[],
  },

  {
    method: 'POST',
    path: '/admin/categories',
    admin: true,
    handler: (ctx) => {
      const all: CategoryFlat[] = []
      const walk = (nodes: CategoryFlat[]) => {
        nodes.forEach((n) => {
          all.push(n)
          walk(n.children ?? [])
        })
      }
      walk(mockCategories)

      const id = Math.max(...all.map((c) => c.id)) + 1
      const parentId = ctx.body.parent_id ? Number(ctx.body.parent_id) : null
      const node: CategoryFlat = {
        id,
        parent_id: parentId,
        name: String(ctx.body.name ?? ''),
        icon: ctx.body.icon ? String(ctx.body.icon) : null,
        sort_order: Number(ctx.body.sort_order ?? 0),
        is_active: Number(ctx.body.is_active ?? 1),
        children: [],
      }
      if (parentId === null) {
        mockCategories.push(node)
      } else {
        const parent = all.find((c) => c.id === parentId)
        if (!parent) fail(3004, '父分类不存在', 404)
        parent.children = [...(parent.children ?? []), node]
      }
      categoryFlatById.set(id, node)
      return node
    },
  },

  {
    method: 'PUT',
    path: '/admin/categories/:id',
    admin: true,
    handler: (ctx) => {
      const node = categoryFlatById.get(num(ctx.params.id, 0))
      if (!node) fail(3004, '分类不存在', 404)
      const b = ctx.body
      if (b.name !== undefined) node.name = String(b.name)
      if (b.icon !== undefined) node.icon = String(b.icon)
      if (b.sort_order !== undefined) node.sort_order = Number(b.sort_order)
      if (b.is_active !== undefined) node.is_active = Number(b.is_active)
      return node
    },
  },

  {
    method: 'DELETE',
    path: '/admin/categories/:id',
    admin: true,
    handler: (ctx) => {
      const id = num(ctx.params.id, 0)
      const node = categoryFlatById.get(id)
      if (!node) fail(3004, '分类不存在', 404)
      if (node.children?.length) fail(3005, '该分类下还有子分类，无法删除')
      const used = mockState.products.filter((p) => p.category_id === id).length
      if (used > 0) fail(3005, `该分类下还有 ${used} 个商品，无法删除`)

      const idx = mockCategories.findIndex((c) => c.id === id)
      if (idx >= 0) {
        mockCategories.splice(idx, 1)
      } else {
        mockCategories.forEach((parent) => {
          const ci = (parent.children ?? []).findIndex((c) => c.id === id)
          if (ci >= 0) parent.children!.splice(ci, 1)
        })
      }
      categoryFlatById.delete(id)
      return null
    },
  },

  {
    method: 'GET',
    path: '/admin/users',
    admin: true,
    handler: (ctx) => {
      const { page, size } = pageParams(ctx)
      let list = mockState.users.map(publicUser)
      if (ctx.query.keyword) {
        const kw = ctx.query.keyword.toLowerCase()
        list = list.filter(
          (u) =>
            u.username.toLowerCase().includes(kw) ||
            u.email.toLowerCase().includes(kw) ||
            (u.nickname ?? '').includes(ctx.query.keyword!),
        )
      }
      if (ctx.query.status !== undefined) {
        list = list.filter((u) => String(u.status) === ctx.query.status)
      }
      return paginate(list, page, size)
    },
  },

  {
    method: 'PUT',
    path: '/admin/users/:id/status',
    admin: true,
    handler: (ctx) => {
      const u = mockState.getUser(num(ctx.params.id, 0))
      if (!u) fail(2008, '用户不存在', 404)
      u.status = Number(ctx.body.status ?? 1)
      return publicUser(u)
    },
  },

  {
    method: 'GET',
    path: '/admin/coupons',
    admin: true,
    handler: () => mockCoupons,
  },

  {
    method: 'POST',
    path: '/admin/coupons',
    admin: true,
    handler: (ctx) => {
      const id = Math.max(...mockCoupons.map((c) => c.id)) + 1
      const c: Coupon = {
        id,
        name: String(ctx.body.name ?? ''),
        type: (ctx.body.type as Coupon['type']) ?? 'full_reduction',
        threshold: String(ctx.body.threshold ?? '0.00'),
        amount: ctx.body.amount ? String(ctx.body.amount) : null,
        discount: ctx.body.discount ? String(ctx.body.discount) : null,
        max_discount: ctx.body.max_discount ? String(ctx.body.max_discount) : null,
        total_count: Number(ctx.body.total_count ?? 0),
        received_count: 0,
        per_user_limit: Number(ctx.body.per_user_limit ?? 1),
        start_at: String(ctx.body.start_at ?? nowIso()),
        end_at: String(ctx.body.end_at ?? addMinutes(nowIso(), 60 * 24 * 30)),
        is_active: 1,
        received: false,
      }
      mockCoupons.push(c)
      return c
    },
  },
]

/* ------------------------------------------------------------
   复合逻辑（被多个 handler 复用）
   ------------------------------------------------------------ */

/** 组装购物车视图：Redis 里只有 id + 数量，商品信息在这里补齐 */
function buildCartView(userId: number) {
  const c = mockState.cart(userId)
  const items = [...c.entries()].map(([pid, entry]) => {
    const p = mockState.getProduct(pid)
    let invalid = false
    let reason: string | undefined

    if (!p || mockState.deletedProductIds.has(pid)) {
      invalid = true
      reason = '商品已下架'
    } else if (p.status === 0) {
      invalid = true
      reason = '商品已下架'
    } else if (p.stock < entry.quantity) {
      invalid = true
      reason = p.stock <= 0 ? '已售罄' : `库存仅剩 ${p.stock} 件`
    }

    return {
      product_id: pid,
      quantity: entry.quantity,
      selected: entry.selected,
      added_at: entry.added_at,
      product: p ?? null,
      invalid,
      invalid_reason: reason,
    }
  })

  // 失效的排在后面，方便用户先看到能买的
  items.sort((a, b) => Number(a.invalid) - Number(b.invalid) || b.added_at.localeCompare(a.added_at))

  const validSelected = items.filter((i) => i.selected && !i.invalid)
  const total = validSelected.reduce(
    (s, i) => s + Number(i.product!.price) * i.quantity,
    0,
  )
  const count = items.filter((i) => !i.invalid).reduce((s, i) => s + i.quantity, 0)

  return {
    items,
    count,
    selected_count: validSelected.reduce((s, i) => s + i.quantity, 0),
    total_amount: total.toFixed(2),
    pay_amount: total.toFixed(2),
  }
}

/** 结算预览：金额试算 + 可用券 */
function buildOrderPreview(ctx: MockContext) {
  const ids = ((ctx.body.cart_item_ids as number[] | undefined) ?? []).map(Number)
  if (ids.length === 0) fail(1001, '请先选择要结算的商品')

  const c = mockState.cart(ctx.userId!)
  const entries = ids
    .map((pid) => {
      const e = c.get(pid)
      const p = mockState.getProduct(pid)
      return e && p ? { product: p, quantity: e.quantity } : null
    })
    .filter((x): x is { product: Product; quantity: number } => x !== null)

  if (entries.length === 0) fail(4003, '购物车为空')

  const total = entries.reduce((s, e) => s + Number(e.product.price) * e.quantity, 0)

  // 运费：满 99 免运费，否则 12 元
  const freight = total >= 99 ? 0 : 12

  // 可用券
  const mine = mockState.couponsOf(ctx.userId!).map(hydrateUserCoupon)
  const usable = mine
    .filter((uc) => uc.status === 'unused' && couponDiscount(uc, total) > 0)
    .sort((a, b) => couponDiscount(b, total) - couponDiscount(a, total))

  const bestId = usable[0]?.id ?? null

  // coupon_id 的三种语义要分清楚，否则前端无法表达「不使用优惠券」：
  //   · 字段缺省（undefined）→ 自动用最省的那张（首次进结算页的默认体验）
  //   · 显式传 null        → 明确不使用任何券
  //   · 传具体 id          → 用指定的那张
  const hasCouponField = Object.prototype.hasOwnProperty.call(ctx.body, 'coupon_id')
  const chosenId = hasCouponField
    ? (ctx.body.coupon_id === null ? null : Number(ctx.body.coupon_id))
    : bestId

  const chosen = chosenId === null ? undefined : usable.find((uc) => uc.id === chosenId)
  const discountCents = chosen ? couponDiscount(chosen, total) : 0

  const items = entries.map((e, i) => ({
    id: i,
    product_id: e.product.id,
    product_name: e.product.name,
    product_image: e.product.main_image,
    price: e.product.price,
    quantity: e.quantity,
    subtotal: (Number(e.product.price) * e.quantity).toFixed(2),
  }))

  // 实付不能为负
  const payCents = Math.max(0, Math.round(total * 100) - discountCents + Math.round(freight * 100))

  return {
    items,
    total_amount: total.toFixed(2),
    discount_amount: (discountCents / 100).toFixed(2),
    freight_amount: freight.toFixed(2),
    pay_amount: (payCents / 100).toFixed(2),
    coupon_id: chosenId,
    available_coupons: usable,
    best_coupon_id: bestId,
  }
}

/** 按 order_no 找订单，并校验归属 */
function findOrder(ctx: MockContext): Order {
  const o = mockState.orders.find((x) => x.order_no === ctx.params.order_no)
  if (!o) fail(4001, '订单不存在', 404)
  return o
}
