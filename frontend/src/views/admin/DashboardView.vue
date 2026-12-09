<script setup lang="ts">
/**
 * 数据看板。
 *
 * 布局逻辑：先给人「今天怎么样」（4 个大盘数字），
 * 再给「有什么要处理」（待发货 / 待支付，可点直达），
 * 最后才是「什么卖得好」（Top5）。
 * 后台首页的价值在于驱动动作，不在于好看。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, adminApi } from '@/api'
import type { DashboardStats } from '@/types'
import AppImage from '@/components/AppImage.vue'
import MoneyText from '@/components/MoneyText.vue'
import EmptyState from '@/components/EmptyState.vue'
import { toast } from '@/utils/toast'

const router = useRouter()

const stats = ref<DashboardStats | null>(null)
const loading = ref(true)

async function load() {
  loading.value = true
  try {
    stats.value = await adminApi.stats()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载统计数据失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)

/** 条形图归一化基数。留 1 兜底，避免全 0 时除零得到 NaN 宽度 */
const maxSales = computed(() =>
  Math.max(1, ...(stats.value?.hot_products ?? []).map((p) => p.sales)),
)

function barWidth(sales: number): string {
  return `${Math.round((sales / maxSales.value) * 100)}%`
}

/** 待处理卡片直达对应筛选的订单列表 —— 看板上看到数字的下一步永远是去处理它 */
function goOrders(status: 'paid' | 'pending') {
  router.push({ name: 'admin-orders', query: { status } })
}
</script>

<template>
  <div class="space-y-8">
    <!-- ---------- 大盘数字 ---------- -->
    <section>
      <p class="eyebrow mb-3">今日概览</p>

      <div v-if="loading" class="grid grid-cols-2 lg:grid-cols-4 gap-px bg-rule">
        <div v-for="i in 4" :key="i" class="bg-paper p-5">
          <div class="skeleton h-3 w-16" />
          <div class="skeleton h-8 w-24 mt-3" />
        </div>
      </div>

      <div v-else-if="stats" class="grid grid-cols-2 lg:grid-cols-4 gap-px bg-rule border border-rule">
        <div class="bg-paper p-5">
          <p class="eyebrow">今日订单</p>
          <p class="mt-2 font-display text-3xl tnum leading-none">{{ stats.today_order_count }}</p>
          <p class="mt-2 text-xs text-ink-3">笔</p>
        </div>

        <div class="bg-paper p-5">
          <p class="eyebrow">今日销售额</p>
          <div class="mt-2">
            <MoneyText :value="stats.today_sales_amount" size="lg" />
          </div>
          <p class="mt-2 text-xs text-ink-3">不含未支付与已取消</p>
        </div>

        <div class="bg-paper p-5">
          <p class="eyebrow">总用户数</p>
          <p class="mt-2 font-display text-3xl tnum leading-none">{{ stats.total_user_count }}</p>
          <p class="mt-2 text-xs text-ink-3">位</p>
        </div>

        <div class="bg-paper p-5">
          <p class="eyebrow">总商品数</p>
          <p class="mt-2 font-display text-3xl tnum leading-none">{{ stats.total_product_count }}</p>
          <p class="mt-2 text-xs text-ink-3">件（不含已删除）</p>
        </div>
      </div>
    </section>

    <!-- ---------- 待处理 ---------- -->
    <section v-if="stats">
      <p class="eyebrow mb-3">待处理事项</p>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <button
          class="card text-left p-5 hover:border-rule-strong transition-colors flex items-center justify-between gap-4"
          @click="goOrders('paid')"
        >
          <div>
            <p class="text-sm text-ink-2">待发货</p>
            <p class="mt-1.5 font-display text-2xl tnum leading-none">
              {{ stats.pending_ship_count }}
              <span class="text-sm font-sans text-ink-3">单</span>
            </p>
          </div>
          <span class="text-xs text-ink-3">去发货 →</span>
        </button>

        <button
          class="card text-left p-5 hover:border-rule-strong transition-colors flex items-center justify-between gap-4"
          @click="goOrders('pending')"
        >
          <div>
            <p class="text-sm text-ink-2">待支付</p>
            <p class="mt-1.5 font-display text-2xl tnum leading-none">
              {{ stats.pending_payment_count }}
              <span class="text-sm font-sans text-ink-3">单</span>
            </p>
          </div>
          <span class="text-xs text-ink-3">去查看 →</span>
        </button>
      </div>
    </section>

    <!-- ---------- 热销 Top5 ---------- -->
    <section v-if="stats">
      <div class="flex items-baseline justify-between mb-3">
        <p class="eyebrow">热销 Top 5</p>
        <p class="text-xs text-ink-3">按累计销量</p>
      </div>

      <div class="card p-5">
        <EmptyState v-if="!stats.hot_products.length" title="还没有销量数据" glyph="·" />

        <ul v-else class="divide-y divide-rule">
          <li
            v-for="p in stats.hot_products"
            :key="p.product_id"
            class="flex items-center gap-4 py-3 first:pt-0 last:pb-0"
          >
            <AppImage
              :src="p.main_image"
              :seed="p.name"
              :alt="p.name"
              aspect="none"
              class="w-11 h-11 shrink-0"
            />

            <div class="flex-1 min-w-0">
              <p class="text-sm truncate">{{ p.name }}</p>
              <!-- 纯 CSS 横向条形图：最大值归一化，一眼看出差距 -->
              <div class="mt-2 h-1.5 bg-paper-3 w-full">
                <div class="h-full bg-ink" :style="{ width: barWidth(p.sales) }" />
              </div>
            </div>

            <span class="shrink-0 w-14 text-right text-sm tnum text-ink-2">{{ p.sales }}</span>
          </li>
        </ul>
      </div>
    </section>
  </div>
</template>
