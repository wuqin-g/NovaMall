<script setup lang="ts">
/**
 * 后台外壳（父路由组件）。
 *
 * 为什么侧栏用深色 bg-night：
 * 商城前台是暖纸底，后台进入深色工作区，用户一眼就能分清
 * 「我在改数据」和「我在逛店」两种状态，不用靠返回按钮找上下文。
 *
 * 移动端不做抽屉（要写焦点陷阱、遮罩、手势，性价比低），
 * 直接把侧栏压成顶部一行 + 横向滚动，简单可靠。
 */
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'

interface NavItem {
  /** 用路由 name 判断高亮，而不是 path */
  name: string
  to: string
  label: string
}

/**
 * ⚠️ 导航项一律用 name 匹配高亮。
 * 如果用 router-link-active 匹配 path，'/admin' 是所有子路由的前缀，
 * 结果就是无论停在哪个页面「数据看板」都亮着 —— 后台最常见的高亮 bug。
 */
const navItems: NavItem[] = [
  { name: 'admin-dashboard', to: '/admin', label: '数据看板' },
  { name: 'admin-products', to: '/admin/products', label: '商品管理' },
  { name: 'admin-orders', to: '/admin/orders', label: '订单管理' },
  { name: 'admin-categories', to: '/admin/categories', label: '分类管理' },
  { name: 'admin-users', to: '/admin/users', label: '用户管理' },
  { name: 'admin-coupons', to: '/admin/coupons', label: '优惠券管理' },
]

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

/** 面包屑右侧的标题直接取路由 meta，新增后台页面不用改这里 */
const pageTitle = computed(() => (route.meta.title as string | undefined) ?? '后台管理')
const adminName = computed(() => userStore.displayName || '管理员')

function isActive(name: string): boolean {
  return route.name === name
}

async function logout() {
  // store 内部已经吞掉后端登出失败，本地状态一定会被清干净
  await userStore.logout()
  toast.success('已退出登录')
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="min-h-screen bg-paper text-ink lg:pl-[220px]">
    <!-- ---------- 侧栏 ---------- -->
    <aside
      class="bg-night text-paper-2 lg:fixed lg:inset-y-0 lg:left-0 lg:w-[220px] lg:flex lg:flex-col"
    >
      <!-- 品牌 -->
      <div
        class="h-14 lg:h-auto px-4 lg:px-5 lg:pt-6 lg:pb-5 flex items-baseline gap-2 border-b border-white/10 shrink-0"
      >
        <RouterLink
          to="/"
          class="font-display text-lg text-paper leading-none"
          style="font-variation-settings: 'WONK' 1"
        >
          NovaMall
        </RouterLink>
        <span class="eyebrow text-paper-2/40">后台</span>
      </div>

      <!-- 导航：移动端横排可滚动，桌面端竖排 -->
      <nav class="flex lg:flex-col gap-0.5 px-2 py-2 lg:py-4 overflow-x-auto lg:overflow-x-visible">
        <RouterLink
          v-for="item in navItems"
          :key="item.name"
          :to="item.to"
          class="shrink-0 px-3 py-2 text-sm border-l-2 transition-colors whitespace-nowrap"
          :class="
            isActive(item.name)
              ? 'border-accent text-paper bg-night-2'
              : 'border-transparent text-paper-2/55 hover:text-paper hover:bg-night-2/60'
          "
        >
          {{ item.label }}
        </RouterLink>
      </nav>

      <!-- 底部：当前管理员 + 出入口 -->
      <div
        class="lg:mt-auto border-t border-white/10 px-4 py-3 flex lg:block items-center justify-between gap-3"
      >
        <div class="min-w-0">
          <p class="eyebrow text-paper-2/35">当前管理员</p>
          <p class="mt-0.5 text-sm text-paper truncate">{{ adminName }}</p>
        </div>
        <div class="flex items-center gap-1 lg:mt-3">
          <RouterLink
            to="/"
            class="text-xs text-paper-2/60 hover:text-paper px-2 py-1 transition-colors"
          >
            返回商城前台
          </RouterLink>
          <span class="text-paper-2/20">|</span>
          <button
            class="text-xs text-paper-2/60 hover:text-paper px-2 py-1 transition-colors"
            @click="logout"
          >
            退出登录
          </button>
        </div>
      </div>
    </aside>

    <!-- ---------- 内容区 ---------- -->
    <div class="flex flex-col min-h-screen lg:min-h-screen">
      <header class="sticky top-0 z-30 bg-paper/92 backdrop-blur border-b border-rule">
        <div class="px-4 lg:px-8 h-14 flex items-center gap-3">
          <span class="eyebrow">后台管理</span>
          <span class="text-ink-4 select-none">/</span>
          <h1 class="font-display text-lg font-semibold tracking-[-0.01em]">{{ pageTitle }}</h1>
        </div>
      </header>

      <main class="flex-1 px-4 lg:px-8 py-5 lg:py-8">
        <RouterView />
      </main>
    </div>
  </div>
</template>
