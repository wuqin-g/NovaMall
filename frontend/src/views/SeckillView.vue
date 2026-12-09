<script setup lang="ts">
/**
 * 限时秒杀。
 *
 * 秒杀下单是异步落库的：接口返回的是「已排队」，真实订单由后台任务生成。
 * 所以抢购成功后只提示、不跳订单页 —— 跳过去只会看到一个还不存在的订单。
 * 倒计时用本地时间推进，每秒刷新一次。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, seckillApi } from '@/api'
import AppImage from '@/components/AppImage.vue'
import EmptyState from '@/components/EmptyState.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import MoneyText from '@/components/MoneyText.vue'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import { formatCountdown, formatRemaining } from '@/utils/format'
import type { SeckillActivity } from '@/types'

const router = useRouter()
const userStore = useUserStore()

const activities = ref<SeckillActivity[]>([])
const loading = ref(true)
const now = ref(Date.now())
/** 正在抢购的活动 id，用来做按钮 loading 与防重复提交 */
const buyingId = ref<number | null>(null)

let ticker: ReturnType<typeof setInterval> | undefined

const ongoing = computed(() => activities.value.filter((a) => a.status === 1))
const upcoming = computed(() => activities.value.filter((a) => a.status === 0))
const ended = computed(() => activities.value.filter((a) => a.status === 2))

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

/** 活动剩余/待开始的毫秒数 */
function remainMs(a: SeckillActivity): number {
  const target = a.status === 0 ? a.start_at : a.end_at
  return new Date(target).getTime() - now.value
}

function countdownText(a: SeckillActivity): string {
  return formatCountdown(remainMs(a))
}

function remainText(a: SeckillActivity): string {
  return formatRemaining(remainMs(a))
}

function soldPercent(a: SeckillActivity): string {
  if (a.total_stock <= 0) return '100%'
  const pct = Math.min(100, Math.round((a.sold_count / a.total_stock) * 100))
  return `${pct}%`
}

function soldOut(a: SeckillActivity): boolean {
  return a.status !== 1 || a.remaining_stock <= 0
}

async function load(): Promise<void> {
  loading.value = true
  try {
    activities.value = await seckillApi.activities()
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    loading.value = false
  }
}

async function grab(a: SeckillActivity): Promise<void> {
  if (buyingId.value !== null) return
  if (!userStore.isLoggedIn) {
    toast.info('请先登录')
    router.push({ name: 'login', query: { redirect: '/seckill' } })
    return
  }

  buyingId.value = a.id
  try {
    const res = await seckillApi.order(a.id)
    // 明确不跳订单页：订单还在异步生成中
    toast.success(res.message || '已排队，订单生成中，请稍后到订单列表查看')
    await load()
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    buyingId.value = null
  }
}

onMounted(() => {
  load()
  ticker = setInterval(() => (now.value = Date.now()), 1000)
})

onUnmounted(() => {
  if (ticker) clearInterval(ticker)
})
</script>

<template>
  <div class="mx-auto max-w-[1320px] px-6 py-10 md:py-14">
    <header class="border-b border-rule pb-6">
      <p class="eyebrow flex items-center gap-2">
        <span v-if="ongoing.length" class="live-dot" />
        限时秒杀
      </p>
      <h1 class="section-title mt-2">手快有，手慢无</h1>
      <p class="mt-3 text-sm text-ink-2">秒杀订单为异步生成，抢购成功后请稍后到订单列表查看。</p>
    </header>

    <div v-if="loading" class="mt-10">
      <LoadingBlock variant="row" :count="3" />
    </div>

    <EmptyState
      v-else-if="!activities.length"
      glyph="·"
      title="当前没有秒杀活动"
      description="活动通常在每个整点开启，晚点再来看看。"
      action-text="去逛商品"
      @action="router.push('/products')"
    />

    <template v-else>
      <!-- ================= 进行中 ================= -->
      <section v-if="ongoing.length" class="mt-12">
        <h2 class="eyebrow border-b border-rule pb-3">进行中（{{ ongoing.length }}）</h2>
        <ul class="mt-6 space-y-4">
          <li
            v-for="a in ongoing"
            :key="a.id"
            class="card p-4 md:p-5 grid md:grid-cols-12 gap-5 items-center reveal"
          >
            <RouterLink :to="`/products/${a.product_id}`" class="md:col-span-2 w-full border border-rule">
              <AppImage
                :src="a.product?.main_image"
                :alt="a.product?.name"
                :seed="a.product?.name"
              />
            </RouterLink>

            <div class="md:col-span-5 min-w-0">
              <RouterLink
                :to="`/products/${a.product_id}`"
                class="font-display text-lg leading-snug hover:text-accent transition-colors line-clamp-2"
              >
                {{ a.product?.name ?? `商品 #${a.product_id}` }}
              </RouterLink>
              <div class="mt-2 flex items-baseline gap-3 flex-wrap">
                <MoneyText :value="a.seckill_price" size="lg" accent />
                <MoneyText v-if="a.product?.original_price" :value="a.product.original_price" strike />
              </div>

              <!-- 库存进度 -->
              <div class="mt-3 max-w-xs">
                <div class="h-1.5 bg-paper-3 overflow-hidden">
                  <span class="block h-full bg-accent transition-all" :style="{ width: soldPercent(a) }" />
                </div>
                <p class="mt-1.5 text-[11.5px] text-ink-3 tnum">
                  已抢 {{ a.sold_count }} / {{ a.total_stock }} · 剩余
                  <span :class="a.remaining_stock <= 5 ? 'text-accent' : ''">{{ a.remaining_stock }}</span>
                  件
                </p>
              </div>
            </div>

            <div class="md:col-span-3 text-left md:text-center">
              <p class="eyebrow">距结束</p>
              <p class="font-display text-3xl tnum mt-1">{{ countdownText(a) }}</p>
              <p class="text-[11px] text-ink-3 mt-1">{{ remainText(a) }}</p>
            </div>

            <div class="md:col-span-2">
              <button
                class="btn btn-accent btn-lg btn-block"
                :disabled="soldOut(a) || buyingId !== null"
                @click="grab(a)"
              >
                {{ a.remaining_stock <= 0 ? '已抢光' : buyingId === a.id ? '排队中…' : '立即抢购' }}
              </button>
            </div>
          </li>
        </ul>
      </section>

      <!-- ================= 即将开始 ================= -->
      <section v-if="upcoming.length" class="mt-14">
        <h2 class="eyebrow border-b border-rule pb-3">即将开始（{{ upcoming.length }}）</h2>
        <ul class="mt-6 grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          <li v-for="a in upcoming" :key="a.id" class="card p-4 flex gap-4 items-center">
            <RouterLink :to="`/products/${a.product_id}`" class="w-20 shrink-0 border border-rule">
              <AppImage
                :src="a.product?.main_image"
                :alt="a.product?.name"
                :seed="a.product?.name"
              />
            </RouterLink>
            <div class="min-w-0 flex-1">
              <p class="text-[13.5px] text-ink line-clamp-2">{{ a.product?.name }}</p>
              <div class="mt-2 flex items-baseline gap-2">
                <MoneyText :value="a.seckill_price" accent />
                <MoneyText v-if="a.product?.original_price" :value="a.product.original_price" strike />
              </div>
              <p class="mt-2 text-[11.5px] text-ink-3 tnum">
                距开始 <span class="font-display text-base text-ink">{{ countdownText(a) }}</span>
              </p>
            </div>
          </li>
        </ul>
      </section>

      <!-- ================= 已结束 ================= -->
      <section v-if="ended.length" class="mt-14">
        <h2 class="eyebrow border-b border-rule pb-3">已结束（{{ ended.length }}）</h2>
        <ul class="mt-6 grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          <li
            v-for="a in ended"
            :key="a.id"
            class="card p-4 flex gap-4 items-center opacity-55"
          >
            <RouterLink :to="`/products/${a.product_id}`" class="w-20 shrink-0 border border-rule grayscale">
              <AppImage
                :src="a.product?.main_image"
                :alt="a.product?.name"
                :seed="a.product?.name"
              />
            </RouterLink>
            <div class="min-w-0 flex-1">
              <p class="text-[13.5px] text-ink-2 line-clamp-2">{{ a.product?.name }}</p>
              <div class="mt-2 flex items-center gap-2">
                <MoneyText :value="a.seckill_price" size="sm" />
                <span class="tag tag-muted">已结束</span>
              </div>
              <p class="mt-2 text-[11.5px] text-ink-3">售出 {{ a.sold_count }} 件</p>
            </div>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
