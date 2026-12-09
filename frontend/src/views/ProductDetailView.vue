<script setup lang="ts">
/**
 * 商品详情。
 *
 * 描述字段是 Markdown 文本，但这里【故意不引入 markdown 解析库】：
 * 为一个描述区装一个解析器 + 配套样式不划算，且容易引入 XSS 面。
 * 直接用 whitespace-pre-wrap 按纯文本渲染，换行保留、缩进可读，
 * 对演示项目已经足够。真实项目要富文本时再换成受控的渲染器。
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, productApi } from '@/api'
import AppImage from '@/components/AppImage.vue'
import EmptyState from '@/components/EmptyState.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import MoneyText from '@/components/MoneyText.vue'
import { useCartStore } from '@/stores/cart'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import { formatRelative, starArray } from '@/utils/format'
import type { ProductDetail, ReviewListResult } from '@/types'

const route = useRoute()
const router = useRouter()
const cartStore = useCartStore()
const userStore = useUserStore()

const id = computed(() => Number(route.params.id))

const detail = ref<ProductDetail | null>(null)
const loading = ref(true)
const loadError = ref('')

const activeIndex = ref(0)
const quantity = ref(1)
const adding = ref(false)

const reviewResult = ref<ReviewListResult | null>(null)
const reviewLoading = ref(false)

const images = computed<Array<string | null>>(() => {
  const d = detail.value
  if (!d) return []
  const list: Array<string | null> = []
  if (d.main_image) list.push(d.main_image)
  for (const img of d.images ?? []) {
    if (img && !list.includes(img)) list.push(img)
  }
  return list.length ? list : [null]
})

const currentImage = computed(() => images.value[activeIndex.value] ?? null)
const soldOut = computed(() => (detail.value?.stock ?? 0) <= 0)
const lowStock = computed(() => {
  const s = detail.value?.stock ?? 0
  return s > 0 && s <= 10
})
const maxQty = computed(() => Math.max(1, Math.min(detail.value?.stock ?? 1, 99)))

const stars = computed(() => starArray(Number(reviewResult.value?.stats.average ?? 0)))
const maxDistribution = computed(() =>
  Math.max(1, ...(reviewResult.value?.stats.distribution ?? [1])),
)
function distributionPercent(count: number): string {
  return `${Math.round((count / maxDistribution.value) * 100)}%`
}

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

async function loadDetail(): Promise<void> {
  loading.value = true
  loadError.value = ''
  detail.value = null
  try {
    detail.value = await productApi.detail(id.value)
    activeIndex.value = 0
    quantity.value = 1
  } catch (e) {
    loadError.value = errMsg(e)
  } finally {
    loading.value = false
  }
}

async function loadReviews(page = 1, append = false): Promise<void> {
  reviewLoading.value = true
  try {
    const res = await productApi.reviews(id.value, page, 10)
    reviewResult.value =
      append && reviewResult.value
        ? { ...res, items: [...reviewResult.value.items, ...res.items] }
        : res
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    reviewLoading.value = false
  }
}

function step(delta: number): void {
  quantity.value = Math.min(maxQty.value, Math.max(1, quantity.value + delta))
}

function onQtyInput(e: Event): void {
  const el = e.target as HTMLInputElement
  const n = Math.min(maxQty.value, Math.max(1, Number(el.value) || 1))
  el.value = String(n)
  quantity.value = n
}

/** 未登录时统一在这里拦下，带上 redirect 让登录后能回到本页 */
function requireLogin(): boolean {
  if (userStore.isLoggedIn) return true
  toast.info('请先登录')
  router.push({ name: 'login', query: { redirect: route.fullPath } })
  return false
}

/**
 * 立即购买目前也走「加入购物车 → 去购物车」的路径。
 * 结算页读的是购物车的勾选项，若绕过购物车直接下单，
 * 前端就得自己造一份临时结算数据，反而和后端的选中逻辑不一致。
 */
async function handleAdd(goCart: boolean): Promise<void> {
  const d = detail.value
  if (!d || !requireLogin()) return
  adding.value = true
  try {
    await cartStore.add(d.id, quantity.value)
    toast.success('已加入购物车')
    if (goCart) router.push('/cart')
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    adding.value = false
  }
}

// 同一个组件实例复用于不同商品（/products/1 → /products/2）时要重新拉数据
watch(
  id,
  () => {
    if (!Number.isFinite(id.value)) return
    loadDetail()
    reviewResult.value = null
    loadReviews(1)
  },
  { immediate: true },
)
</script>

<template>
  <div class="mx-auto max-w-[1320px] px-6 py-8 md:py-12">
    <!-- 加载中 -->
    <div v-if="loading" class="grid lg:grid-cols-2 gap-10">
      <div class="skeleton aspect-square" />
      <div class="space-y-4 pt-2">
        <div class="skeleton h-8 w-4/5" />
        <div class="skeleton h-4 w-2/5" />
        <div class="skeleton h-12 w-1/2 mt-6" />
        <div class="skeleton h-4 w-1/3" />
        <div class="skeleton h-11 w-full mt-6" />
      </div>
    </div>

    <!-- 加载失败 -->
    <EmptyState
      v-else-if="!detail"
      glyph="!"
      title="商品打不开"
      :description="loadError || '商品可能已下架或被删除。'"
      action-text="回到商品列表"
      @action="router.push('/products')"
    />

    <template v-else>
      <!-- ================= 主区 ================= -->
      <div class="grid lg:grid-cols-2 gap-10 lg:gap-16">
        <!-- 画廊 -->
        <div>
          <AppImage
            :src="currentImage"
            :alt="detail.name"
            :seed="detail.name"
            class="border border-rule"
          />
          <div v-if="images.length > 1" class="mt-3 flex gap-3 overflow-x-auto pb-1">
            <button
              v-for="(img, i) in images"
              :key="i"
              class="w-16 h-16 shrink-0 border transition-colors"
              :class="i === activeIndex ? 'border-accent' : 'border-rule hover:border-rule-strong'"
              :aria-label="`查看第 ${i + 1} 张图`"
              @click="activeIndex = i"
            >
              <AppImage :src="img" :alt="detail.name" :seed="detail.name" />
            </button>
          </div>
        </div>

        <!-- 信息 -->
        <div>
          <p class="eyebrow">{{ detail.category_name }}</p>
          <h1 class="mt-3 font-display text-[1.9rem] leading-[1.15] tracking-[-0.02em]">
            {{ detail.name }}
          </h1>
          <p v-if="detail.subtitle" class="mt-3 text-[15px] text-ink-2 leading-relaxed">
            {{ detail.subtitle }}
          </p>

          <div class="mt-7 flex items-baseline gap-4 flex-wrap">
            <MoneyText :value="detail.price" size="xl" accent />
            <MoneyText v-if="detail.original_price" :value="detail.original_price" strike />
          </div>

          <div class="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-[13px] text-ink-3 tnum">
            <span>已售 {{ detail.sales }}</span>
            <span>库存 {{ detail.stock }} {{ detail.unit }}</span>
            <span v-if="lowStock" class="tag tag-warn">仅剩 {{ detail.stock }} 件</span>
            <span v-else-if="soldOut" class="tag tag-muted">已售罄</span>
          </div>

          <hr class="my-7 rule" />

          <!-- 数量 -->
          <div class="flex items-center gap-5">
            <span class="eyebrow">数量</span>
            <div class="inline-flex items-center border border-rule">
              <button
                class="w-9 h-9 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-paper-2 disabled:opacity-30 disabled:hover:bg-transparent"
                :disabled="quantity <= 1 || soldOut"
                aria-label="减少数量"
                @click="step(-1)"
              >
                −
              </button>
              <input
                type="number"
                class="w-12 h-9 text-center text-sm tnum bg-transparent border-x border-rule"
                :value="quantity"
                :disabled="soldOut"
                aria-label="购买数量"
                @change="onQtyInput"
              />
              <button
                class="w-9 h-9 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-paper-2 disabled:opacity-30 disabled:hover:bg-transparent"
                :disabled="quantity >= maxQty || soldOut"
                aria-label="增加数量"
                @click="step(1)"
              >
                +
              </button>
            </div>
            <span class="text-xs text-ink-3">最多 {{ maxQty }} 件</span>
          </div>

          <!-- 操作 -->
          <div class="mt-8 flex flex-col sm:flex-row gap-3">
            <button
              class="btn btn-outline btn-lg flex-1"
              :disabled="soldOut || adding"
              @click="handleAdd(false)"
            >
              {{ soldOut ? '已售罄' : adding ? '加入中…' : '加入购物车' }}
            </button>
            <button
              class="btn btn-accent btn-lg flex-1"
              :disabled="soldOut || adding"
              @click="handleAdd(true)"
            >
              {{ soldOut ? '已售罄' : '立即购买' }}
            </button>
          </div>

          <p v-if="soldOut" class="field-error mt-3">该商品暂时无货，补货后可再次购买。</p>

          <ul class="mt-8 pt-6 border-t border-rule space-y-2 text-xs text-ink-3">
            <li>· 满 99 元包邮，未满收取 12 元运费</li>
            <li>· 正品保障，七天无理由退换</li>
            <li>· 下单后请在 30 分钟内完成支付</li>
          </ul>
        </div>
      </div>

      <!-- ================= 描述 ================= -->
      <section class="mt-16 md:mt-24">
        <h2 class="section-title border-b border-rule pb-4">商品描述</h2>
        <!-- 这里按纯文本渲染，不解析 Markdown（见文件顶部注释） -->
        <p
          v-if="detail.description"
          class="mt-6 max-w-3xl text-[15px] leading-[1.9] text-ink-2 whitespace-pre-wrap"
        >
          {{ detail.description }}
        </p>
        <p v-else class="mt-6 text-sm text-ink-3">商家暂未填写商品描述。</p>
      </section>

      <!-- ================= 评价 ================= -->
      <section class="mt-16 md:mt-24">
        <h2 class="section-title border-b border-rule pb-4">用户评价</h2>

        <div v-if="reviewLoading && !reviewResult" class="mt-8">
          <LoadingBlock variant="row" :count="3" />
        </div>

        <template v-else-if="reviewResult">
          <!-- 评分统计 -->
          <div class="mt-8 grid md:grid-cols-12 gap-8 items-start">
            <div class="md:col-span-4">
              <div class="flex items-baseline gap-2">
                <span class="font-display text-5xl tnum">{{ reviewResult.stats.average }}</span>
                <span class="text-sm text-ink-3">/ 5</span>
              </div>
              <div class="mt-2 flex items-center gap-1 text-accent text-lg" aria-label="平均星级">
                <span v-for="(on, i) in stars" :key="i" :class="on ? 'text-accent' : 'text-ink-4'">
                  ★
                </span>
              </div>
              <p class="mt-2 text-xs text-ink-3 tnum">共 {{ reviewResult.stats.total }} 条评价</p>
            </div>

            <div class="md:col-span-8 space-y-2">
              <div
                v-for="n in 5"
                :key="n"
                class="flex items-center gap-3 text-xs text-ink-3"
              >
                <span class="w-8 tnum shrink-0">{{ 6 - n }} 星</span>
                <span class="flex-1 h-1.5 bg-paper-3 overflow-hidden">
                  <span
                    class="block h-full bg-accent"
                    :style="{ width: distributionPercent(reviewResult.stats.distribution[5 - n] ?? 0) }"
                  />
                </span>
                <span class="w-8 text-right tnum shrink-0">
                  {{ reviewResult.stats.distribution[5 - n] ?? 0 }}
                </span>
              </div>
            </div>
          </div>

          <!-- 列表 -->
          <div v-if="!reviewResult.items.length" class="mt-10 text-sm text-ink-3">
            还没有人评价这件商品。
          </div>

          <ul v-else class="mt-10 border-t border-rule">
            <li
              v-for="r in reviewResult.items"
              :key="r.id"
              class="py-6 border-b border-rule grid md:grid-cols-12 gap-4"
            >
              <div class="md:col-span-3 flex items-center gap-3">
                <span
                  class="w-8 h-8 bg-paper-3 text-ink-2 text-xs flex items-center justify-center font-display shrink-0"
                >
                  {{ (r.is_anonymous ? '匿' : r.username).slice(0, 1) }}
                </span>
                <div class="min-w-0">
                  <p class="text-[13px] text-ink truncate">
                    {{ r.is_anonymous ? '匿名用户' : r.username }}
                  </p>
                  <p class="text-[11px] text-ink-3">{{ formatRelative(r.created_at) }}</p>
                </div>
              </div>

              <div class="md:col-span-9">
                <div class="text-accent text-sm" aria-label="评分">
                  <span v-for="(on, i) in starArray(r.rating)" :key="i" :class="on ? '' : 'text-ink-4'">
                    ★
                  </span>
                </div>
                <p v-if="r.content" class="mt-2 text-sm text-ink-2 leading-relaxed whitespace-pre-wrap">
                  {{ r.content }}
                </p>
              </div>
            </li>
          </ul>

          <div
            v-if="reviewResult.page < reviewResult.pages"
            class="mt-8 flex justify-center"
          >
            <button
              class="btn btn-outline btn-sm"
              :disabled="reviewLoading"
              @click="loadReviews(reviewResult.page + 1, true)"
            >
              {{ reviewLoading ? '加载中…' : '加载更多评价' }}
            </button>
          </div>
        </template>
      </section>
    </template>
  </div>
</template>
