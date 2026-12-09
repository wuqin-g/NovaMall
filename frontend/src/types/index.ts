/* ============================================================
   与后端 Pydantic schema 一一对应的类型定义
   ------------------------------------------------------------
   这些类型不是"差不多就行"的注释，是接口契约的可执行版本。
   后端返回的字段变了，这里改了 TS 立刻报错，比运行时报 undefined 强。

   ⚠️ 金额字段是 string 不是 number
      后端把 Decimal 序列化成字符串传输，避免 JS 浮点精度丢失。
      199.00 传成 number 会变成 199；0.1+0.2 会变成 0.30000000000000004。
      展示直接用，计算时用 utils/money.ts 里的工具函数。
   ============================================================ */

/** 统一响应体 */
export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

/** 分页响应 */
export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
}

/** 分页请求参数 */
export interface PageParams {
  page?: number
  size?: number
}

/* ------------------------------------------------------------
   用户与认证
   ------------------------------------------------------------ */

export type UserRole = 'user' | 'admin'

export interface User {
  id: number
  username: string
  email: string
  nickname: string | null
  avatar: string | null
  role: UserRole
  /** 1 正常 / 0 禁用 */
  status: number
  last_login_at?: string | null
  created_at: string
}

export interface LoginResult {
  access_token: string
  refresh_token: string
  token_type: string
  /** access_token 有效期，秒 */
  expires_in: number
  user: User
}

export interface RefreshResult {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface RegisterPayload {
  username: string
  email: string
  password: string
  confirm_password: string
  nickname?: string
}

export interface Address {
  id: number
  receiver_name: string
  receiver_phone: string
  province: string
  city: string
  district: string
  detail: string
  postal_code: string | null
  is_default: number
}

export type AddressPayload = Omit<Address, 'id'>

export interface ProfilePayload {
  nickname?: string
  email?: string
  avatar?: string
}

/* ------------------------------------------------------------
   分类与商品
   ------------------------------------------------------------ */

export interface Category {
  id: number
  name: string
  icon: string | null
  sort_order: number
  children: Category[]
}

/** 管理端用的扁平分类（带 parent_id / is_active） */
export interface CategoryFlat {
  id: number
  parent_id: number | null
  name: string
  icon: string | null
  sort_order: number
  is_active: number
  children?: CategoryFlat[]
}

export type ProductSort = 'default' | 'price_asc' | 'price_desc' | 'sales_desc' | 'newest'

export interface ProductQuery extends PageParams {
  category_id?: number
  keyword?: string
  min_price?: string
  max_price?: string
  sort?: ProductSort
}

export interface Product {
  id: number
  name: string
  subtitle: string | null
  main_image: string | null
  /** 字符串，如 "6999.00" */
  price: string
  original_price: string | null
  stock: number
  sales: number
  category_id: number
  /** 1 上架 / 0 下架 */
  status: number
}

export interface ProductDetail extends Product {
  description: string | null
  unit: string
  category_name: string
  images: string[]
  created_at: string
}

/* ------------------------------------------------------------
   购物车
   ------------------------------------------------------------ */

/** 购物车条目：Redis 里只存 product_id + quantity + selected，商品信息是实时查出来的 */
export interface CartItem {
  product_id: number
  quantity: number
  selected: boolean
  added_at: string
  /** 商品可能已下架或删除，此时 product 为 null 或 invalid 为 true */
  product: Product | null
  /** true 表示商品已失效，不能结算，前端要标灰 */
  invalid: boolean
  /** 失效原因："已下架" / "已删除" / "库存不足" */
  invalid_reason?: string
}

export interface CartSummary {
  items: CartItem[]
  /** 购物车商品种类数 */
  count: number
  /** 已勾选的商品总件数 */
  selected_count: number
  /** 已勾选商品的原价合计 */
  total_amount: string
  /** 已勾选商品应付合计（未算优惠券） */
  pay_amount: string
}

/* ------------------------------------------------------------
   订单
   ------------------------------------------------------------ */

export type OrderStatus = 'pending' | 'paid' | 'shipped' | 'finished' | 'canceled'

export interface OrderItem {
  id: number
  product_id: number
  product_name: string
  product_image: string | null
  price: string
  quantity: number
  subtotal: string
}

export interface AddressSnapshot {
  receiver_name: string
  receiver_phone: string
  province: string
  city: string
  district: string
  detail: string
}

export interface Order {
  id: number
  order_no: string
  status: OrderStatus
  /** 下单用户。后台列表要用它显示「谁下的单」——
   *  注意不能拿 address_snapshot.receiver_name 代替，收货人可能是别人 */
  user_id: number
  username: string
  total_amount: string
  discount_amount: string
  freight_amount: string
  pay_amount: string
  remark: string | null
  address_snapshot: AddressSnapshot
  items: OrderItem[]
  paid_at: string | null
  shipped_at: string | null
  finished_at: string | null
  canceled_at: string | null
  cancel_reason: string | null
  created_at: string
  /** 待支付订单的自动取消时间，前端据此做倒计时 */
  expires_at: string | null
}

export interface OrderPreviewPayload {
  address_id: number
  /** 要结算的商品 id 列表（对应购物车 Hash 的 field，即 product_id） */
  cart_item_ids: number[]
  /**
   * 优惠券有以下三种语义，别传错：
   *   · 不传（undefined）→ 后端自动选最省的那张
   *   · 传 null          → 明确不使用优惠券
   *   · 传具体 id        → 用指定那张（值是 user_coupons.id，不是 coupons.id）
   */
  coupon_id?: number | null
}

export interface CreateOrderPayload extends OrderPreviewPayload {
  remark?: string
}

export interface OrderPreview {
  items: OrderItem[]
  total_amount: string
  discount_amount: string
  freight_amount: string
  pay_amount: string
  /** 当前选择使用的券 */
  coupon_id: number | null
  /** 该订单可用的券列表（已按优惠力度降序） */
  available_coupons: UserCoupon[]
  /** 系统推荐的最优券 id，没券可用时为 null */
  best_coupon_id: number | null
}

/* ------------------------------------------------------------
   优惠券
   ------------------------------------------------------------ */

export type CouponType = 'full_reduction' | 'discount'
export type UserCouponStatus = 'unused' | 'used' | 'expired'

export interface Coupon {
  id: number
  name: string
  type: CouponType
  threshold: string
  amount: string | null
  discount: string | null
  max_discount: string | null
  total_count: number
  received_count: number
  per_user_limit: number
  start_at: string
  end_at: string
  is_active: number
  /** 当前用户是否已领取（未登录时恒为 false） */
  received: boolean
}

export interface UserCoupon {
  id: number
  coupon_id: number
  status: UserCouponStatus
  order_id: number | null
  received_at: string
  used_at: string | null
  expired_at: string
  coupon: Coupon
}

export interface AvailableCoupons {
  amount: string
  coupons: UserCoupon[]
  best_coupon_id: number | null
}

/* ------------------------------------------------------------
   秒杀
   ------------------------------------------------------------ */

export interface SeckillActivity {
  id: number
  product_id: number
  seckill_price: string
  total_stock: number
  sold_count: number
  per_user_limit: number
  start_at: string
  end_at: string
  /** 0 未开始 / 1 进行中 / 2 已结束 */
  status: number
  product: Product | null
  /** 剩余库存（走 Redis 预扣库存，与 sold_count 可能短暂不一致） */
  remaining_stock: number
}

export interface SeckillDetail extends SeckillActivity {
  /** 服务器当前时间，用于校准前端倒计时（避免本机时间不准） */
  server_time: string
}

/* ------------------------------------------------------------
   评价
   ------------------------------------------------------------ */

export interface Review {
  id: number
  user_id: number
  username: string
  user_avatar: string | null
  product_id: number
  rating: number
  content: string | null
  images: string[]
  is_anonymous: number
  created_at: string
}

export interface ReviewStats {
  average: string
  total: number
  /** 各星级数量，下标 0 对应 1 星 */
  distribution: number[]
}

export interface ReviewListResult {
  items: Review[]
  total: number
  page: number
  size: number
  pages: number
  stats: ReviewStats
}

export interface CreateReviewPayload {
  order_id: number
  product_id: number
  rating: number
  content?: string
  images?: string[]
  is_anonymous?: number
}

/* ------------------------------------------------------------
   后台管理
   ------------------------------------------------------------ */

export interface DashboardStats {
  today_order_count: number
  today_sales_amount: string
  total_user_count: number
  total_product_count: number
  pending_ship_count: number
  pending_payment_count: number
  hot_products: Array<{
    product_id: number
    name: string
    main_image: string | null
    sales: number
  }>
}

export interface ProductPayload {
  category_id: number
  name: string
  subtitle?: string | null
  description?: string | null
  main_image?: string | null
  price: string
  original_price?: string | null
  stock: number
  unit?: string
  status?: number
  images?: string[]
}

export interface AdminProductQuery extends PageParams {
  keyword?: string
  category_id?: number
  status?: number
}

export interface AdminOrderQuery extends PageParams {
  status?: OrderStatus
  order_no?: string
  user_id?: number
}

export interface CategoryPayload {
  parent_id?: number | null
  name: string
  icon?: string | null
  sort_order?: number
  is_active?: number
}

export interface AdminUserQuery extends PageParams {
  keyword?: string
  role?: UserRole
  status?: number
}

export interface CouponPayload {
  name: string
  type: CouponType
  threshold: string
  amount?: string | null
  discount?: string | null
  max_discount?: string | null
  total_count: number
  per_user_limit: number
  start_at: string
  end_at: string
}

/** 文件上传返回 */
export interface UploadResult {
  url: string
  filename: string
  size: number
}
