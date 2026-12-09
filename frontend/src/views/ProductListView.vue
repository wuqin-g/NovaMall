<script setup lang="ts">
/**
 * 商品列表。
 *
 * URL 是筛选状态的唯一来源：任何筛选操作都先 router.replace 写回 query，
 * 再由 watch(route.query) 触发请求。这样刷新、分享链接、前进后退
 * 都能还原到同一份结果，不需要在组件里维护第二套筛选状态。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, productApi } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import Pagination from '@/components/Pagination.vue'
import ProductCard from '@/components/ProductCard.vue'
import { toast } from '@/utils/toast'
import type { Category, Paginated, Product, ProductSort } from '@/types'

const route = useRoute()
const router = useRouter()

const PAGE_SIZE = 20
const QUERY_KEYS = ['category_id', 'keyword', 'min_price', 'max_price', 'sort', 'page'] as const

const SORTS: Array<{ value: ProductSort; label: string }> = [
  { value: 'default', label: '综合' },
  { value: 'sales_desc', label: '销量' },
  { value: 'newest', label: '最新' },
  { value: 'price_asc', label: '价格 ↑' },
  { value: 'price_desc', label: '价格 ↓' },
]

const PRICES: Array<{ label: string; min: string; max: string }> = [
  { label: '全部', min: '', max: '' },
  { label: '500 以下', min: '', max: '500' },
  { label: '500 – 2000', min: '500', max: '2000' },
  { label: '2000 – 5000', min: '2000', max: '5000' },
  { label: '5000 以上', min: '5000', max: '' },
]

const categories = ref<Category[]>([])
const result = ref<Paginated<Product> | null>(null)
const loading = ref(true)

/** 自定义价格输入框的草稿，点「确定」才写回 URL */
const minDraft = ref('')
const maxDraft = ref('')

function qstr(v: unknown): string {
  if (typeof v === 'string') return v
  if (Array.isArray(v) && typeof v[0] === 'string') return v[0]
  return ''
}

const categoryId = computed(() => {
  const raw = qstr(route.query.category_id)
  return raw ? Number(raw) : null
})
const keyword = computed(() => qstr(route.query.keyword))
const minPrice = computed(() => qstr(route.query.min_price))
const maxPrice = computed(() => qstr(route.query.max_price))
const sort = computed<ProductSort>(() => {
  const raw = qstr(route.query.sort)
  return SORTS.some((s) => s.value === raw) ? (raw as ProductSort) : 'default'
})
const page = computed(() => Math.max(1, Number(qstr(route.query.page)) || 1))

const hasFilter = computed(
  () => !!(categoryId.value || keyword.value || minPrice.value || maxPrice.value),
)

/** 白名单过滤，避免把无关 query 带进商品列表链接 */
function currentQuery(): Record<string, string> {
  const out: Record<string, string> = {}
  for (const key of QUERY_KEYS) {
    const v = qstr(route.query[key])
    if (v) out[key] = v
  }
  return out
}

function apply(
  patch: Record<string, string | number | null | undefined>,
  resetPage = true,
): void {
  const next = currentQuery()
  for (const [k, v] of Object.entries(patch)) {
    if (v === null || v === undefined || v === '') delete next[k]
    else next[k] = String(v)
  }
  if (resetPage) delete next.page
  router.replace({ name: 'products', query: next })
}

function submitPrice(): void {
  apply({ min_price: minDraft.value, max_price: maxDraft.value })
}

function clearAll(): void {
  router.replace({ name: 'products', query: {} })
}

async function fetchList(): Promise<void> {
  loading.value = true
  try {
    result.value = await productApi.list({
      page: page.value,
      size: PAGE_SIZE,
      category_id: categoryId.value ?? undefined,
      keyword: keyword.value || undefined,
      min_price: minPrice.value || undefined,
      max_price: maxPrice.value || undefined,
      sort: sort.value,
    })
  } catch (e) {
    toast.error(e instanceof ApiError ? e.message : '商品加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    categories.value = await productApi.categories()
  } catch (e) {
    toast.error(e instanceof ApiError ? e.message : '分类加载失败')
  }
})

watch(
  () => route.query,
  () => {
    minDraft.value = minPrice.value
    maxDraft.value = maxPrice.value
    fetchList()
  },
  { immediate: true },
)
</script>

<template>
  <div class="mx-auto max-w-[1320px] px-6 py-10 md:py-14">
    <!-- 页眉 -->
    <header class="border-b border-rule pb-6">
      <p class="eyebrow">全部商品</p>
      <div class="mt-2 flex flex-wrap items-end justify-between gap-4">
        <h1 class="section-title">
          {{ keyword ? `“${keyword}” 的搜索结果` : '浏览全部单品' }}
        </h1>
        <p v-if="result" class="text-sm text-ink-3 tnum">共 {{ result.total }} 件</p>
      </div>
    </header>

    <div class="mt-8 flex flex-col lg:flex-row gap-10 lg:gap-14">
      <!-- ================= 左：筛选 ================= -->
      <aside class="lg:w-56 shrink-0">
        <div class="lg:sticky lg:top-28 space-y-9">
          <div>
            <p class="eyebrow mb-3">分类</p>
            <ul class="space-y-1.5 text-sm">
              <li>
                <button
                  class="text-left transition-colors"
                  :class="categoryId === null ? 'text-accent' : 'text-ink-2 hover:text-ink'"
                  @click="apply({ category_id: null })"
                >
                  全部分类
                </button>
              </li>
              <li v-for="cat in categories" :key="cat.id">
                <button
                  class="text-left transition-colors"
                  :class="categoryId === cat.id ? 'text-accent' : 'text-ink-2 hover:text-ink'"
                  @click="apply({ category_id: cat.id })"
                >
                  {{ cat.name }}
                </button>
                <ul v-if="cat.children.length" class="mt-1.5 ml-2 pl-3 border-l border-rule space-y-1.5">
                  <li v-for="sub in cat.children" :key="sub.id">
                    <button
                      class="text-left text-[13px] transition-colors"
                      :class="categoryId === sub.id ? 'text-accent' : 'text-ink-3 hover:text-ink-2'"
                      @click="apply({ category_id: sub.id })"
                    >
                      {{ sub.name }}
                    </button>
                  </li>
                </ul>
              </li>
            </ul>
          </div>

          <div>
            <p class="eyebrow mb-3">价格</p>
            <ul class="space-y-1.5 text-sm">
              <li v-for="p in PRICES" :key="p.label">
                <button
                  class="text-left transition-colors"
                  :class="
                    minPrice === p.min && maxPrice === p.max
                      ? 'text-accent'
                      : 'text-ink-2 hover:text-ink'
                  "
                  @click="apply({ min_price: p.min, max_price: p.max })"
                >
                  {{ p.label }}
                </button>
              </li>
            </ul>

            <div class="mt-4 flex items-center gap-2">
              <input
                v-model="minDraft"
                type="number"
                min="0"
                placeholder="最低"
                class="field-boxed w-full text-[13px] tnum !px-2 !py-1.5"
                aria-label="最低价"
                @keyup.enter="submitPrice"
              />
              <span class="text-ink-4">–</span>
              <input
                v-model="maxDraft"
                type="number"
                min="0"
                placeholder="最高"
                class="field-boxed w-full text-[13px] tnum !px-2 !py-1.5"
                aria-label="最高价"
                @keyup.enter="submitPrice"
              />
            </div>
            <button class="btn btn-outline btn-sm btn-block mt-2" @click="submitPrice">
              应用价格区间
            </button>
          </div>

          <button v-if="hasFilter" class="btn btn-ghost btn-sm !px-0 text-ink-3" @click="clearAll">
            清除全部筛选 ×
          </button>
        </div>
      </aside>

      <!-- ================= 右：结果 ================= -->
      <div class="flex-1 min-w-0">
        <!-- 排序 -->
        <div class="flex items-center gap-1 flex-wrap border-b border-rule pb-4">
          <span class="eyebrow mr-3">排序</span>
          <button
            v-for="s in SORTS"
            :key="s.value"
            class="px-3 py-1.5 text-[13px] transition-colors"
            :class="sort === s.value ? 'bg-ink text-paper' : 'text-ink-2 hover:text-ink hover:bg-paper-2'"
            @click="apply({ sort: s.value === 'default' ? null : s.value })"
          >
            {{ s.label }}
          </button>
        </div>

        <div v-if="loading" class="mt-8">
          <LoadingBlock variant="card" :count="10" />
        </div>

        <template v-else-if="result && result.items.length">
          <div
            class="mt-8 grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-x-5 gap-y-10"
          >
            <ProductCard v-for="(p, i) in result.items" :key="p.id" :product="p" :index="i" />
          </div>

          <div class="mt-14">
            <Pagination
              :page="result.page"
              :size="result.size"
              :total="result.total"
              @change="(p: number) => apply({ page: p }, false)"
            />
          </div>
        </template>

        <EmptyState
          v-else
          glyph="空"
          title="没有找到符合条件的商品"
          :description="hasFilter ? '试着放宽价格区间或换个分类看看。' : '这个分类下暂时还没有上架商品。'"
          :action-text="hasFilter ? '清除筛选' : '返回首页'"
          @action="hasFilter ? clearAll() : router.push('/')"
        />
      </div>
    </div>
  </div>
</template>
