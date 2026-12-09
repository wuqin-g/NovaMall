<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppHeader from '@/components/AppHeader.vue'
import AppFooter from '@/components/AppFooter.vue'
import ToastHost from '@/components/ToastHost.vue'
import MockBanner from '@/components/MockBanner.vue'
import { useUserStore } from '@/stores/user'
import { useCartStore } from '@/stores/cart'
import { USE_MOCK } from '@/api'

const route = useRoute()
const userStore = useUserStore()
const cartStore = useCartStore()

/** 后台有独立的侧栏布局，不套商城的头和脚 */
const isAdminArea = computed(() => route.path.startsWith('/admin'))

onMounted(() => {
  // 登录态彻底失效时（refresh token 也过期了）由 request.ts 回调到这里。
  // 用回调而不是让 request.ts 直接 import router，是为了避免循环依赖。
  userStore.bindAuthExpiredHandler(() => {
    window.location.href = `/login?redirect=${encodeURIComponent(route.fullPath)}`
  })
})

// 登录后拉一次购物车（角标要用）；登出后清空
watch(
  () => userStore.isLoggedIn,
  (loggedIn) => {
    if (loggedIn) {
      cartStore.load().catch(() => {})
    } else {
      cartStore.reset()
    }
  },
  { immediate: true },
)
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <!-- mock 模式提示条：避免"为什么数据不对"的困惑 -->
    <MockBanner v-if="USE_MOCK && !isAdminArea" />

    <AppHeader v-if="!isAdminArea" />

    <main class="flex-1">
      <RouterView v-slot="{ Component }">
        <Transition name="fade" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>

    <AppFooter v-if="!isAdminArea" />

    <ToastHost />
  </div>
</template>
