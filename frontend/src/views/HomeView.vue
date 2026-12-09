<script setup lang="ts">
/**
 * 首页。
 *
 * 刻意做成「重排版、轻组件」：首屏是非对称的编辑风专栏，
 * 商品复用 ProductCard，分类用「编号 + 文字」的目录感排版，
 * 而不是图标卡片墙 —— 后者是电商模板最没有辨识度的部分。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ApiError, productApi, seckillApi } from '@/api'
import AppImage from '@/components/AppImage.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import MoneyText from '@/components/MoneyText.vue'
import ProductCard from '@/components/ProductCard.vue'
import { toast } from '@/utils/toast'
import { formatCountdown } from '@/utils/format'
import type { Category, Product, SeckillActivity } from '@/types'

const hotProducts = ref<Product[]>([])
const categories = ref<Category[]>([])
const seckill = ref<SeckillActivity | null>(null)
const hotLoading = ref(true)
const categoryLoading = ref(true)

/** 秒杀倒计时的「当前时间」。每秒推进一次，倒计时才真的在走 */
const now = ref(Date.now())
let ticker: ReturnType<typeof setInterval> | undefined

const heroImage = computed(() => hotProducts.value[0]?.main_image ?? null)

const countdown = computed(() => {
  const end = seckill.value ? new Date(seckill.value.end_at).getTime() : 0
  return formatCountdown(end - now.value)
})

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

onMounted(async () => {
  // 三个请求互不依赖，并行发：谁先回来谁先渲染，不必互相等
  productApi
    .hot(10)
    .then((list) => {
      hotProducts.value = list
    })
    .catch((e) => toast.error(errMsg(e)))
    .finally(() => {
      hotLoading.value = false
    })

  productApi
    .categories()
    .then((list) => {
      categories.value = list
    })
    .catch((e) => toast.error(errMsg(e)))
    .finally(() => {
      categoryLoading.value = false
    })

  try {
    const list = await seckillApi.activities()
    seckill.value = list.find((a) => a.status === 1) ?? null
  } catch (e) {
    toast.error(errMsg(e))
  }

  // 没有进行中的秒杀就别起定时器，省得空转
  if (seckill.value) ticker = setInterval(() => (now.value = Date.now()), 1000)
})

onUnmounted(() => {
  if (ticker) clearInterval(ticker)
})
</script>

<template>
  <div>
    <!-- ================= 首屏 ================= -->
    <section class="mx-auto max-w-[1320px] px-6 pt-14 pb-16 md:pt-20 md:pb-24">
      <div class="grid lg:grid-cols-12 gap-10 lg:gap-16 items-end">
        <div class="lg:col-span-7">
          <p class="eyebrow reveal">NovaMall · 星云商城</p>

          <h1
            class="mt-5 font-display text-[2.5rem] leading-[1.06] tracking-[-0.03em] md:text-[4rem] reveal"
            style="animation-delay: 70ms; font-variation-settings: 'WONK' 1"
          >
            不追潮流，<br />
            只留下经得起时间的物件。
          </h1>

          <p
            class="mt-7 max-w-xl text-[15px] leading-relaxed text-ink-2 reveal"
            style="animation-delay: 150ms"
          >
            每个品类里，我们只挑真正值得买的那几件：参数透明、价格诚实、售后不打折。
            少一点选择，多一点确定。
          </p>

          <div class="mt-9 flex flex-wrap items-center gap-3 reveal" style="animation-delay: 230ms">
            <RouterLink to="/products" class="btn btn-primary btn-lg">开始挑选</RouterLink>
            <RouterLink to="/seckill" class="btn btn-outline btn-lg">今日秒杀</RouterLink>
          </div>

          <dl
            class="mt-12 flex flex-wrap items-baseline gap-x-12 gap-y-4 border-t border-rule pt-6 reveal"
            style="animation-delay: 310ms"
          >
            <div class="flex items-baseline gap-2">
              <dt class="font-display text-3xl tnum">{{ categories.length || '—' }}</dt>
              <dd class="text-xs text-ink-3">个在售品类</dd>
            </div>
            <div class="flex items-baseline gap-2">
              <dt class="font-display text-3xl tnum">{{ hotProducts.length || '—' }}</dt>
              <dd class="text-xs text-ink-3">件本周热销</dd>
            </div>
            <div class="flex items-baseline gap-2">
              <dt class="font-display text-3xl">99</dt>
              <dd class="text-xs text-ink-3">元起包邮</dd>
            </div>
          </dl>
        </div>

        <div class="lg:col-span-5 reveal" style="animation-delay: 180ms">
          <AppImage
            :src="heroImage"
            alt="本期精选"
            seed="NovaMall"
            aspect="wide"
            class="border border-rule"
          />
          <p class="mt-3 text-[11px] text-ink-3 tracking-wide">
            {{ hotProducts[0]?.name ?? '本期精选单品' }} — 本周销量领先
          </p>
        </div>
      </div>
    </section>

    <!-- ================= 秒杀入口条 ================= -->
    <section v-if="seckill" class="border-y border-rule bg-paper-2">
      <RouterLink
        to="/seckill"
        class="mx-auto max-w-[1320px] px-6 py-5 flex flex-wrap items-center gap-x-8 gap-y-4 group"
      >
        <span class="flex items-center gap-2 eyebrow">
          <span class="live-dot" />
          限时秒杀 · 进行中
        </span>
        <span class="font-display text-lg truncate group-hover:text-accent transition-colors">
          {{ seckill.product?.name ?? '精选单品' }}
        </span>

        <span class="ml-auto flex items-center gap-6">
          <span class="flex items-baseline gap-2">
            <span class="eyebrow">距结束</span>
            <span class="font-display text-2xl tnum">{{ countdown }}</span>
          </span>
          <MoneyText :value="seckill.seckill_price" size="lg" accent />
          <span class="btn btn-accent btn-sm">去抢购</span>
        </span>
      </RouterLink>
    </section>

    <!-- ================= 热销 ================= -->
    <section class="mx-auto max-w-[1320px] px-6 py-16 md:py-24">
      <div class="flex items-end justify-between gap-6 border-b border-rule pb-5">
        <div>
          <p class="eyebrow reveal">热销榜</p>
          <h2 class="section-title mt-2 reveal" style="animation-delay: 60ms">这周卖得最好的十件</h2>
        </div>
        <RouterLink
          to="/products?sort=sales_desc"
          class="shrink-0 text-sm text-ink-2 hover:text-accent transition-colors"
        >
          查看全部 →
        </RouterLink>
      </div>

      <div v-if="hotLoading" class="mt-10">
        <LoadingBlock variant="card" :count="10" />
      </div>

      <div v-else class="mt-10 grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-x-5 gap-y-10">
        <ProductCard
          v-for="(p, i) in hotProducts"
          :key="p.id"
          :product="p"
          :index="i"
        />
      </div>
    </section>

    <!-- ================= 分类目录 ================= -->
    <section class="mx-auto max-w-[1320px] px-6 pb-24">
      <div class="border-b border-rule pb-5">
        <p class="eyebrow">品类目录</p>
        <h2 class="section-title mt-2">从你真正需要的那件开始</h2>
      </div>

      <div v-if="categoryLoading" class="pt-8">
        <LoadingBlock variant="text" :count="6" />
      </div>

      <ul v-else>
        <li
          v-for="(cat, i) in categories"
          :key="cat.id"
          class="grid md:grid-cols-12 gap-x-6 gap-y-3 items-baseline py-6 border-b border-rule"
        >
          <div class="md:col-span-4 flex items-baseline gap-4">
            <span class="font-display text-sm text-ink-4 tnum">
              {{ String(i + 1).padStart(2, '0') }}
            </span>
            <RouterLink
              :to="{ name: 'products', query: { category_id: String(cat.id) } }"
              class="font-display text-xl hover:text-accent transition-colors"
            >
              {{ cat.name }}
            </RouterLink>
          </div>

          <div class="md:col-span-8 flex flex-wrap gap-x-6 gap-y-2">
            <RouterLink
              v-for="sub in cat.children"
              :key="sub.id"
              :to="{ name: 'products', query: { category_id: String(sub.id) } }"
              class="text-sm text-ink-2 hover:text-accent transition-colors"
            >
              {{ sub.name }}
            </RouterLink>
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>
