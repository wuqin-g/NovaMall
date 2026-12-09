/* ============================================================
   格式化工具
   ------------------------------------------------------------
   金额在后端和前端之间全程是【字符串】，不是 number。
   这里只做展示层的加千分位和补零，绝不把它转成 float 再转回来 ——
   那一来一回就会丢精度。
   ============================================================ */

import type { Coupon, OrderStatus, UserCoupon } from '@/types'

/**
 * 给金额加千分位。输入输出都是字符串，中间不经过浮点运算。
 *   "6999.00"   → "6,999.00"
 *   "123456.50" → "123,456.50"
 */
export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '0.00'

  const raw = typeof value === 'number' ? value.toFixed(2) : String(value)
  const negative = raw.startsWith('-')
  const body = negative ? raw.slice(1) : raw

  const [intPart = '0', decPart = '00'] = body.split('.')
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  const decimals = (decPart + '00').slice(0, 2)

  return `${negative ? '-' : ''}${grouped}.${decimals}`
}

/**
 * 金额转「分」用于比较或求和。
 *
 * 前端不应该做金额运算 —— 那应该由后端算好返回。
 * 这个函数只在必须本地比较时用（比如判断是否满减门槛），
 * 用整数分运算避免浮点误差。
 */
export function toCents(value: string | number | null | undefined): number {
  if (value === null || value === undefined || value === '') return 0
  return Math.round(Number(value) * 100)
}

/** 分 → 两位小数字符串 */
export function fromCents(cents: number): string {
  const negative = cents < 0
  const abs = Math.abs(Math.round(cents))
  return `${negative ? '-' : ''}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, '0')}`
}

/* ------------------------------------------------------------
   时间
   ------------------------------------------------------------ */

/**
 * UTC ISO 字符串 → 本地时间展示。
 * 后端统一返回 UTC，转成本地时间是【前端】的职责。
 */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '-'

  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '-'
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** 相对时间："3 分钟前" */
export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return '-'
  const diff = Date.now() - new Date(iso).getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86400_000) return `${Math.floor(diff / 3600_000)} 小时前`
  if (diff < 30 * 86400_000) return `${Math.floor(diff / 86400_000)} 天前`
  return formatDate(iso)
}

/** 毫秒 → "02:35:10"，用于倒计时 */
export function formatCountdown(ms: number): string {
  if (ms <= 0) return '00:00:00'
  const total = Math.floor(ms / 1000)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(h)}:${pad(m)}:${pad(s)}`
}

/** 剩余毫秒 → 短文案："2 天 3 小时" / "5 小时 12 分" */
export function formatRemaining(ms: number): string {
  if (ms <= 0) return '已结束'
  const totalMin = Math.floor(ms / 60000)
  const d = Math.floor(totalMin / 1440)
  const h = Math.floor((totalMin % 1440) / 60)
  const m = totalMin % 60
  if (d > 0) return `${d} 天 ${h} 小时`
  if (h > 0) return `${h} 小时 ${m} 分`
  return `${m} 分钟`
}

/* ------------------------------------------------------------
   业务枚举 → 展示文案
   ------------------------------------------------------------ */

export interface StatusStyle {
  label: string
  /** 对应 style.css 里的 .tag-* 类 */
  tone: 'accent' | 'accent-soft' | 'ink' | 'muted' | 'success' | 'warn' | 'info'
}

export const ORDER_STATUS: Record<OrderStatus, StatusStyle> = {
  pending: { label: '待支付', tone: 'accent' },
  paid: { label: '已支付', tone: 'info' },
  shipped: { label: '已发货', tone: 'warn' },
  finished: { label: '已完成', tone: 'success' },
  canceled: { label: '已取消', tone: 'muted' },
}

export const COUPON_STATUS: Record<UserCoupon['status'], StatusStyle> = {
  unused: { label: '未使用', tone: 'accent' },
  used: { label: '已使用', tone: 'muted' },
  expired: { label: '已过期', tone: 'muted' },
}

export const SECKILL_STATUS: Record<number, StatusStyle> = {
  0: { label: '即将开始', tone: 'info' },
  1: { label: '进行中', tone: 'accent' },
  2: { label: '已结束', tone: 'muted' },
}

/** 券面文案："满 100 减 20" / "8.5 折" */
export function couponValueText(coupon: Coupon): string {
  if (coupon.type === 'full_reduction') {
    return `¥${formatMoney(coupon.amount ?? '0')}`
  }
  // 0.85 → "8.5 折"
  const rate = Number(coupon.discount ?? 1) * 10
  return `${Number(rate.toFixed(1))} 折`
}

/** 券的使用条件文案 */
export function couponConditionText(coupon: Coupon): string {
  const parts: string[] = []
  if (toCents(coupon.threshold) > 0) {
    parts.push(`满 ¥${formatMoney(coupon.threshold)} 可用`)
  } else {
    parts.push('无门槛')
  }
  if (coupon.type === 'discount' && coupon.max_discount) {
    parts.push(`最高减 ¥${formatMoney(coupon.max_discount)}`)
  }
  return parts.join(' · ')
}

/** 价格区间展示 */
export function priceRangeText(min?: string, max?: string): string {
  if (min && max) return `¥${formatMoney(min)} - ¥${formatMoney(max)}`
  if (min) return `¥${formatMoney(min)} 以上`
  if (max) return `¥${formatMoney(max)} 以下`
  return '全部价格'
}

/* ------------------------------------------------------------
   其他
   ------------------------------------------------------------ */

/** 手机号脱敏：138****8001 */
export function maskPhone(phone: string): string {
  if (phone.length < 7) return phone
  return `${phone.slice(0, 3)}****${phone.slice(-4)}`
}

/** 星级数组，用于渲染 5 个星星 */
export function starArray(rating: number): boolean[] {
  return Array.from({ length: 5 }, (_, i) => i < Math.round(rating))
}

/** 防抖 */
export function debounce<T extends (...args: never[]) => void>(fn: T, wait = 300) {
  let timer: ReturnType<typeof setTimeout> | undefined
  return (...args: Parameters<T>) => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => fn(...args), wait)
  }
}
