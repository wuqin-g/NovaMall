# frontend —— 已经写好了，你可以直接用

这个前端是给你**验证后端**用的。后端一行没写的时候它就能跑——内置了一套完整的 mock 数据，
不发任何网络请求。

---

## 一、跑起来

```bash
cd frontend
npm install
npm run dev
```

打开 http://localhost:5173

**演示账号**（mock 用这些，你后端也应该用 `scripts/seed.sql` 里的同名账号）

| 用户名 | 密码 | 角色 |
|---|---|---|
| `admin` | `admin123` | 管理员，能进 `/admin` |
| `zhangsan` | `user123` | 普通用户 |
| `lisi` / `wangwu` | `user123` | 普通用户 |

> npm 慢的话配镜像：`npm config set registry https://registry.npmmirror.com`

---

## 二、从 mock 切到你的后端

**只需要改一个变量。**

```bash
# 新建 frontend/.env.local（这个文件不会被提交）
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

**然后必须重启 dev server**（`Ctrl+C` 再 `npm run dev`）。Vite 不会热更新环境变量。

切换后前端就会真的去请求 `http://localhost:8000`，这时候：

- 后端没起 → 页面提示"无法连接后端服务"
- CORS 没配 → Console 报 `blocked by CORS policy`，见 [`docs/09-FAQ与踩坑.md`](../docs/09-FAQ与踩坑.md)
- 字段对不上 → 见 [`docs/07-前后端对接清单.md`](../docs/07-前后端对接清单.md)

### mock 数据会持久化

mock 状态存在 localStorage 里，所以刷新页面不会掉登录、购物车和订单都还在。

想清空重来，浏览器控制台执行：

```js
__novaResetMock()
```

---

## 三、目录结构

```
frontend/
├── src/
│   ├── api/                  ★ 接口层，你写后端时主要看这里
│   │   ├── request.ts        axios 封装：拦截器 + token 无感刷新队列
│   │   ├── auth.ts           /auth/*
│   │   ├── product.ts        /products, /categories
│   │   ├── cart.ts           /cart
│   │   ├── order.ts          /orders
│   │   ├── coupon.ts         /coupons
│   │   ├── user.ts           /users/profile, /users/addresses
│   │   ├── seckill.ts        /seckill
│   │   ├── review.ts         /reviews
│   │   ├── admin.ts          /admin/*
│   │   ├── file.ts           /files/upload
│   │   └── index.ts          统一出口
│   │
│   ├── mock/                 mock 实现（切片时整个目录会被绕过）
│   │   ├── index.ts          axios adapter：把请求路由到本地 handler
│   │   ├── handlers.ts       57 个接口的假实现
│   │   ├── state.ts          可变状态 + localStorage 持久化
│   │   ├── data.ts           种子数据（100+ 商品、分类、优惠券、秒杀）
│   │   └── errors.ts         MockError
│   │
│   ├── views/                21 个页面
│   │   ├── HomeView.vue          首页
│   │   ├── ProductListView.vue   商品列表（筛选/搜索/排序/分页）
│   │   ├── ProductDetailView.vue 商品详情（图片画廊/评价）
│   │   ├── CartView.vue          购物车
│   │   ├── CheckoutView.vue      结算
│   │   ├── OrderListView.vue     我的订单（状态 tab + 倒计时）
│   │   ├── OrderDetailView.vue   订单详情（状态时间轴）
│   │   ├── SeckillView.vue       秒杀
│   │   ├── CouponView.vue        领券中心 / 我的券
│   │   ├── LoginView.vue         登录
│   │   ├── RegisterView.vue      注册
│   │   ├── ProfileView.vue       个人中心
│   │   ├── AddressView.vue       收货地址
│   │   ├── NotFoundView.vue      404
│   │   └── admin/                后台（7 个）
│   │
│   ├── components/           9 个复用组件
│   │   ├── AppHeader.vue     顶部导航（搜索、购物车角标、用户菜单、分类下拉）
│   │   ├── AppFooter.vue
│   │   ├── AppImage.vue      图片 + 断网降级
│   │   ├── MoneyText.vue     金额展示（统一格式、等宽数字）
│   │   ├── ProductCard.vue   商品卡
│   │   ├── Pagination.vue
│   │   ├── StatusTag.vue     状态标签
│   │   ├── EmptyState.vue
│   │   ├── LoadingBlock.vue  骨架屏
│   │   ├── ConfirmDialog.vue 二次确认
│   │   ├── ToastHost.vue     全局提示
│   │   └── MockBanner.vue    mock 模式提示条
│   │
│   ├── stores/               Pinia
│   │   ├── user.ts           登录态、token、当前用户
│   │   └── cart.ts           购物车、角标数量
│   │
│   ├── router/index.ts       路由 + 登录守卫 + 管理员守卫
│   ├── types/index.ts        ★ 与后端 Pydantic schema 一一对应
│   ├── utils/format.ts       金额/时间/状态格式化
│   ├── utils/toast.ts        轻量提示
│   ├── style.css             ★ 设计系统（Tailwind v4 @theme）
│   └── main.ts
│
├── .env.development          默认配置（mock 开启）
├── .env.production           生产构建配置
└── .env.example              模板
```

---

## 四、几个你写后端时会用到的点

### 1. `types/index.ts` 就是接口契约的代码版

每个类型都和 `docs/05-API接口文档/` 里的响应体一一对应。**你返回的字段和它不一致，前端就会出错。**

特别注意：

| 约定 | 说明 |
|---|---|
| 金额是 `string` | `"6999.00"`，不是数字。传数字会丢精度和格式 |
| 时间是 UTC ISO 字符串 | `"2026-09-14T10:30:00Z"`，前端负责转本地时间 |
| 统一响应体 | `{ code, message, data }`，`code === 0` 为成功 |
| 错误用真实 HTTP 状态码 | 401/403/404/429/400，前端拦截器靠它做统一处理 |

### 2. token 无感刷新在 `api/request.ts`

前端已经实现了完整逻辑：access token 过期收到 401 → 自动用 refresh token 换新的 → 重放原请求。

⚠️ **你的 `/auth/refresh` 必须做 refresh token 轮换**（返回新的 refresh_token），并且**旧的要立刻失效**。
前端的刷新请求走的是一个独立的不带拦截器的 axios 实例，不会死循环——但你后端如果允许同一个 refresh token 反复使用，前端这套机制就白做了。

### 3. 分页格式固定

```json
{ "items": [], "total": 128, "page": 1, "size": 20, "pages": 7 }
```

`pages` = `ceil(total / size)`，**`total` 为 0 时必须是 0**（前端据此显示"暂无数据"）。

### 4. 列表接口必须过滤

商品列表要排除 `status = 0`（下架）和 `is_deleted = 1`（软删除）。**后台列表则要能显示它们**——
后台商品管理页有一列专门标"已删除"。

---

## 五、设计系统

视觉方向是「墨与纸」——暖调编辑风。三条规则写在 `src/style.css` 顶部，改样式前先读一遍。

```
底色   bg-paper / bg-paper-2 / bg-paper-3        逐层加深表示层级
文字   text-ink / text-ink-2 / text-ink-3        逐层减淡
分割线 border-rule                               1px 发丝线
强调   accent（柿子红）                           只用于价格、CTA、售罄标记
字体   font-display（Fraunces 衬线）              标题、价格、大数字
```

**没有阴影堆叠，圆角最多 2px。** 层次靠发丝线和底色深浅区分。

字体走 `@fontsource-variable/*` 本地包，不是 Google Fonts CDN——国内直连加载不出来。
中文用系统字体栈（PingFang SC / 微软雅黑），不加载中文 webfont（一个字库 5MB+，体验极差）。

常用组合类：`.btn` + `.btn-primary`/`.btn-accent`/`.btn-outline`/`.btn-ghost`、`.field`、`.field-boxed`、
`.card`、`.tag-*`、`.table`、`.eyebrow`、`.section-title`、`.tnum`、`.reveal`。

---

## 六、常用命令

```bash
npm run dev          # 开发服务器（:5173）
npm run build        # 生产构建（会先跑类型检查）
npm run preview      # 预览构建产物
npm run type-check   # 只跑类型检查
```

> ⚠️ `type-check` 用的是 `vue-tsc -b`，`-b` 不能省。
> 项目用的是 solution 式 tsconfig，`vue-tsc --noEmit` 会**什么都不检查**就通过。
> 详见 [`docs/09-FAQ与踩坑.md`](../docs/09-FAQ与踩坑.md)。

---

## 七、不要改的东西

除非你清楚在做什么，这几个文件改了会破坏 mock 与真实接口的一致性：

- `src/api/request.ts` —— 拦截器和刷新队列
- `src/types/index.ts` —— 改了它，后端契约就对不上了
- `src/mock/` —— 整个目录只在 mock 模式下生效

`views/` 和 `components/` 里的样式你可以随便改，不影响功能。
