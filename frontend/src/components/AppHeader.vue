<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { productApi } from '@/api'
import { useUserStore } from '@/stores/user'
import { useCartStore } from '@/stores/cart'
import { toast } from '@/utils/toast'
import type { Category } from '@/types'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const cartStore = useCartStore()

const keyword = ref((route.query.keyword as string) ?? '')
const categories = ref<Category[]>([])
/** 正在展开的顶级分类，null 表示关闭 */
const openCategory = ref<number | null>(null)
const userMenuOpen = ref(false)

onMounted(async () => {
  try {
    categories.value = await productApi.categories()
  } catch {
    // 分类加载失败不该阻塞整个导航栏，静默处理
  }
})

// 从别的页面跳回列表时同步搜索框内容
watch(
  () => route.query.keyword,
  (v) => {
    keyword.value = (v as string) ?? ''
  },
)

function submitSearch() {
  router.push({ name: 'products', query: keyword.value ? { keyword: keyword.value } : {} })
  openCategory.value = null
}

function goCategory(id: number) {
  router.push({ name: 'products', query: { category_id: String(id) } })
  openCategory.value = null
}

async function handleLogout() {
  await userStore.logout()
  userMenuOpen.value = false
  toast.success('已退出登录')
  router.push({ name: 'home' })
}

/**
 * 延迟关闭用户菜单。
 * 不能直接 blur 就关 —— blur 会先于 click 触发，菜单在点击生效前就消失了，
 * 结果就是"点了没反应"。留 160ms 让 click 先走完。
 */
function closeUserMenu() {
  setTimeout(() => {
    userMenuOpen.value = false
  }, 160)
}

const displayName = computed(() => userStore.displayName)
const initial = computed(() => displayName.value.slice(0, 1) || '?')
</script>

<template>
  <header class="sticky top-0 z-50 bg-paper/92 backdrop-blur-md border-b border-rule">
    <!-- 顶部细条：mock 提示与快捷入口 -->
    <div class="border-b border-rule/60">
      <div class="mx-auto max-w-[1320px] px-6 h-8 flex items-center justify-between text-[11px] text-ink-3">
        <span class="tracking-wide">正品保障 · 七天无理由退换 · 满 99 包邮</span>
        <div class="flex items-center gap-4">
          <RouterLink to="/seckill" class="hover:text-accent transition-colors">限时秒杀</RouterLink>
          <RouterLink to="/coupons" class="hover:text-accent transition-colors">领券中心</RouterLink>
          <RouterLink
            v-if="userStore.isAdmin"
            to="/admin"
            class="hover:text-accent transition-colors"
          >
            管理后台
          </RouterLink>
        </div>
      </div>
    </div>

    <!-- 主栏 -->
    <div class="mx-auto max-w-[1320px] px-6 h-16 flex items-center gap-8">
      <!-- Logo -->
      <RouterLink to="/" class="flex items-center gap-2.5 shrink-0 group">
        <span class="w-2.5 h-2.5 bg-accent transition-transform duration-300 group-hover:rotate-45" />
        <span
          class="font-display text-[19px] font-semibold tracking-[-0.01em] leading-none"
          style="font-variation-settings: 'WONK' 1"
        >
          NOVAMALL
        </span>
      </RouterLink>

      <!-- 搜索 -->
      <form class="flex-1 max-w-xl relative" @submit.prevent="submitSearch">
        <input
          v-model="keyword"
          type="search"
          placeholder="搜索商品、品牌…"
          class="field !py-2 pr-16"
          aria-label="搜索商品"
        />
        <button
          type="submit"
          class="absolute right-0 top-1/2 -translate-y-1/2 text-xs tracking-widest text-ink-3 hover:text-accent transition-colors uppercase"
        >
          搜索
        </button>
      </form>

      <!-- 右侧 -->
      <nav class="flex items-center gap-1 shrink-0">
        <RouterLink
          to="/cart"
          class="relative px-3 py-2 text-sm text-ink-2 hover:text-ink transition-colors flex items-center gap-1.5"
        >
          购物车
          <span
            v-if="cartStore.count > 0"
            class="min-w-[18px] h-[18px] px-1 inline-flex items-center justify-center bg-accent text-white text-[10px] font-medium tnum"
          >
            {{ cartStore.count > 99 ? '99+' : cartStore.count }}
          </span>
        </RouterLink>

        <!-- 已登录：用户菜单 -->
        <div v-if="userStore.isLoggedIn" class="relative">
          <button
            class="px-3 py-2 text-sm text-ink-2 hover:text-ink transition-colors flex items-center gap-2"
            @click="userMenuOpen = !userMenuOpen"
            @blur="closeUserMenu"
          >
            <span
              class="w-6 h-6 bg-ink text-paper text-[11px] flex items-center justify-center font-display"
            >
              {{ initial }}
            </span>
            <span class="max-w-[80px] truncate">{{ displayName }}</span>
          </button>

          <Transition name="fade">
            <div
              v-if="userMenuOpen"
              class="absolute right-0 top-full mt-1 w-44 bg-white border border-rule py-1 shadow-[0_8px_28px_-12px_rgba(26,23,20,0.28)]"
            >
              <RouterLink
                to="/orders"
                class="block px-4 py-2 text-sm text-ink-2 hover:bg-paper-2 hover:text-ink"
              >
                我的订单
              </RouterLink>
              <RouterLink
                to="/coupons"
                class="block px-4 py-2 text-sm text-ink-2 hover:bg-paper-2 hover:text-ink"
              >
                我的优惠券
              </RouterLink>
              <RouterLink
                to="/profile"
                class="block px-4 py-2 text-sm text-ink-2 hover:bg-paper-2 hover:text-ink"
              >
                个人中心
              </RouterLink>
              <RouterLink
                to="/profile/addresses"
                class="block px-4 py-2 text-sm text-ink-2 hover:bg-paper-2 hover:text-ink"
              >
                收货地址
              </RouterLink>
              <hr class="rule my-1" />
              <RouterLink
                v-if="userStore.isAdmin"
                to="/admin"
                class="block px-4 py-2 text-sm text-accent hover:bg-paper-2"
              >
                管理后台
              </RouterLink>
              <button
                class="block w-full text-left px-4 py-2 text-sm text-ink-3 hover:bg-paper-2 hover:text-ink"
                @mousedown.prevent="handleLogout"
              >
                退出登录
              </button>
            </div>
          </Transition>
        </div>

        <!-- 未登录 -->
        <template v-else>
          <RouterLink to="/login" class="btn btn-ghost btn-sm">登录</RouterLink>
          <RouterLink to="/register" class="btn btn-primary btn-sm">注册</RouterLink>
        </template>
      </nav>
    </div>

    <!-- 分类导航 -->
    <div class="border-t border-rule/60">
      <div class="mx-auto max-w-[1320px] px-6 h-10 flex items-center gap-6 text-sm">
        <RouterLink
          to="/products"
          class="text-ink-2 hover:text-accent transition-colors"
          @mouseenter="openCategory = null"
        >
          全部商品
        </RouterLink>

        <div
          v-for="cat in categories"
          :key="cat.id"
          class="relative h-full flex items-center"
          @mouseenter="openCategory = cat.id"
          @mouseleave="openCategory = null"
        >
          <button
            class="text-ink-2 hover:text-accent transition-colors"
            :class="openCategory === cat.id && 'text-accent'"
            @click="goCategory(cat.id)"
          >
            {{ cat.name }}
          </button>
        </div>
      </div>

      <!-- 二级分类下拉 -->
      <Transition name="fade">
        <div
          v-if="openCategory !== null"
          class="absolute left-0 right-0 top-full bg-white border-b border-rule shadow-[0_12px_32px_-16px_rgba(26,23,20,0.3)]"
          @mouseenter="openCategory = openCategory"
          @mouseleave="openCategory = null"
        >
          <div class="mx-auto max-w-[1320px] px-6 py-5 flex flex-wrap gap-x-8 gap-y-3">
            <button
              v-for="sub in categories.find((c) => c.id === openCategory)?.children ?? []"
              :key="sub.id"
              class="text-sm text-ink-2 hover:text-accent transition-colors"
              @click="goCategory(sub.id)"
            >
              {{ sub.name }}
            </button>
          </div>
        </div>
      </Transition>
    </div>
  </header>
</template>
