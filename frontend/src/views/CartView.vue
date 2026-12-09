<script setup lang="ts">
/**
 * 购物车。
 *
 * 数量修改做了 450ms 防抖：步进器连点、输入框边敲边改都不会每下都发请求。
 * 防抖期间展示的是本地草稿值，请求成功后再交还给服务端真值，
 * 避免前端算出来的数量和后端不一致。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '@/api'
import AppImage from '@/components/AppImage.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import MoneyText from '@/components/MoneyText.vue'
import { useCartStore } from '@/stores/cart'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import { debounce } from '@/utils/format'
import type { CartItem } from '@/types'

const router = useRouter()
const cartStore = useCartStore()
const userStore = useUserStore()

const pageLoading = ref(true)

/** 本地草稿数量 / 待提交数量，key 都是 product_id */
const localQty = reactive<Record<number, number>>({})
const pendingQty = reactive<Record<number, number>>({})

const validItems = computed(() => cartStore.items.filter((i) => !i.invalid))
const invalidItems = computed(() => cartStore.items.filter((i) => i.invalid))
const selectedCount = computed(() => cartStore.summary.selected_count)

/** 失效商品的删除确认 */
const removeTarget = ref<CartItem | null>(null)
const removeOpen = ref(false)
const removing = ref(false)
/** 批量删除失效商品 */
const clearInvalidOpen = ref(false)

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

function displayQty(item: CartItem): number {
  return localQty[item.product_id] ?? item.quantity
}

function subtotalOf(item: CartItem): number {
  return Number(item.product?.price ?? 0) * displayQty(item)
}

/**
 * 防抖提交。用 await 串行发送，避免多个请求同时回来时
 * 后一个响应用旧快照覆盖前一个。
 */
const flushQty = debounce(async () => {
  const entries = Object.entries(pendingQty) as Array<[string, number]>
  if (!entries.length) return
  for (const [k] of entries) delete pendingQty[Number(k)]

  for (const [k, q] of entries) {
    const pid = Number(k)
    try {
      await cartStore.updateQuantity(pid, q)
    } catch (e) {
      toast.error(errMsg(e))
      await cartStore.load().catch(() => {})
    } finally {
      delete localQty[pid]
    }
  }
}, 450)

function setQty(item: CartItem, q: number): void {
  const next = Math.max(1, Math.min(99, q))
  if (next === displayQty(item)) return
  localQty[item.product_id] = next
  pendingQty[item.product_id] = next
  flushQty()
}

function onQtyInput(item: CartItem, e: Event): void {
  const el = e.target as HTMLInputElement
  const n = Math.max(1, Math.min(99, Number(el.value) || 1))
  el.value = String(n)
  setQty(item, n)
}

async function toggleSelect(item: CartItem): Promise<void> {
  try {
    await cartStore.toggleSelected(item.product_id, !item.selected)
  } catch (e) {
    toast.error(errMsg(e))
  }
}

async function toggleSelectAll(): Promise<void> {
  try {
    await cartStore.selectAll(!cartStore.allSelected)
  } catch (e) {
    toast.error(errMsg(e))
  }
}

function askRemove(item: CartItem): void {
  removeTarget.value = item
  removeOpen.value = true
}

async function confirmRemove(): Promise<void> {
  const target = removeTarget.value
  if (!target) return
  removing.value = true
  try {
    await cartStore.remove(target.product_id)
    toast.success('已从购物车移除')
    removeOpen.value = false
    removeTarget.value = null
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    removing.value = false
  }
}

async function confirmClearInvalid(): Promise<void> {
  removing.value = true
  try {
    // 逐个删：接口没有批量删除，串行执行保证每一步都拿到最新购物车
    for (const item of invalidItems.value) {
      await cartStore.remove(item.product_id)
    }
    toast.success('已清理失效商品')
    clearInvalidOpen.value = false
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    removing.value = false
  }
}

function goCheckout(): void {
  if (selectedCount.value === 0) return
  router.push('/checkout')
}

onMounted(async () => {
  if (!userStore.isLoggedIn) {
    router.replace({ name: 'login', query: { redirect: '/cart' } })
    return
  }
  try {
    await cartStore.load()
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    pageLoading.value = false
  }
})
</script>

<template>
  <div class="mx-auto max-w-[1320px] px-6 py-10 md:py-14">
    <header class="border-b border-rule pb-6">
      <p class="eyebrow">购物车</p>
      <div class="mt-2 flex flex-wrap items-end justify-between gap-4">
        <h1 class="section-title">待结算清单</h1>
        <p v-if="!pageLoading" class="text-sm text-ink-3 tnum">
          共 {{ cartStore.count }} 件商品
        </p>
      </div>
    </header>

    <div v-if="pageLoading" class="mt-10">
      <LoadingBlock variant="row" :count="4" />
    </div>

    <EmptyState
      v-else-if="!cartStore.items.length"
      glyph="空"
      title="购物车还是空的"
      description="挑几件喜欢的放进来，满 99 元包邮。"
      action-text="去逛逛"
      @action="router.push('/products')"
    />

    <template v-else>
      <!-- ================= 有效商品 ================= -->
      <div v-if="validItems.length" class="mt-6 overflow-x-auto">
        <table class="table min-w-[760px]">
          <thead>
            <tr>
              <th class="w-10">
                <input
                  type="checkbox"
                  class="accent-accent w-4 h-4 cursor-pointer"
                  :checked="cartStore.allSelected"
                  aria-label="全选"
                  @change="toggleSelectAll"
                />
              </th>
              <th>商品</th>
              <th class="w-28">单价</th>
              <th class="w-36">数量</th>
              <th class="w-28 text-right">小计</th>
              <th class="w-16" />
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in validItems" :key="item.product_id">
              <td>
                <input
                  type="checkbox"
                  class="accent-accent w-4 h-4 cursor-pointer"
                  :checked="item.selected"
                  :aria-label="`选择 ${item.product?.name}`"
                  @change="toggleSelect(item)"
                />
              </td>

              <td>
                <div class="flex items-center gap-4 min-w-0">
                  <RouterLink :to="`/products/${item.product_id}`" class="w-16 shrink-0 border border-rule">
                    <AppImage
                      :src="item.product?.main_image"
                      :alt="item.product?.name"
                      :seed="item.product?.name"
                    />
                  </RouterLink>
                  <div class="min-w-0">
                    <RouterLink
                      :to="`/products/${item.product_id}`"
                      class="text-[13.5px] text-ink hover:text-accent transition-colors line-clamp-2"
                    >
                      {{ item.product?.name }}
                    </RouterLink>
                    <p v-if="item.product?.subtitle" class="mt-1 text-[11.5px] text-ink-3 line-clamp-1">
                      {{ item.product.subtitle }}
                    </p>
                  </div>
                </div>
              </td>

              <td><MoneyText :value="item.product?.price" size="sm" /></td>

              <td>
                <div class="inline-flex items-center border border-rule">
                  <button
                    class="w-8 h-8 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-paper-2 disabled:opacity-30 disabled:hover:bg-transparent"
                    :disabled="displayQty(item) <= 1"
                    aria-label="减少数量"
                    @click="setQty(item, displayQty(item) - 1)"
                  >
                    −
                  </button>
                  <input
                    type="number"
                    class="w-11 h-8 text-center text-sm tnum bg-transparent border-x border-rule"
                    :value="displayQty(item)"
                    :aria-label="`${item.product?.name} 数量`"
                    @change="onQtyInput(item, $event)"
                  />
                  <button
                    class="w-8 h-8 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-paper-2 disabled:opacity-30 disabled:hover:bg-transparent"
                    :disabled="displayQty(item) >= 99"
                    aria-label="增加数量"
                    @click="setQty(item, displayQty(item) + 1)"
                  >
                    +
                  </button>
                </div>
              </td>

              <td class="text-right">
                <MoneyText :value="subtotalOf(item)" accent />
              </td>

              <td class="text-right">
                <button
                  class="text-xs text-ink-3 hover:text-accent transition-colors"
                  @click="askRemove(item)"
                >
                  移除
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- ================= 失效商品 ================= -->
      <section v-if="invalidItems.length" class="mt-12">
        <div class="flex items-center justify-between border-b border-rule pb-3">
          <h2 class="eyebrow">
            失效商品（{{ invalidItems.length }}）
            <span class="ml-2 normal-case tracking-normal text-ink-4">
              本站暂不支持移入收藏，可直接移除
            </span>
          </h2>
          <button
            class="text-xs text-ink-3 hover:text-accent transition-colors"
            @click="clearInvalidOpen = true"
          >
            清空失效商品
          </button>
        </div>

        <ul>
          <li
            v-for="item in invalidItems"
            :key="item.product_id"
            class="flex items-center gap-4 py-4 border-b border-rule opacity-60"
          >
            <div class="w-14 shrink-0 border border-rule grayscale">
              <AppImage
                :src="item.product?.main_image"
                :alt="item.product?.name"
                :seed="item.product?.name"
              />
            </div>
            <div class="flex-1 min-w-0">
              <p class="text-[13.5px] text-ink-2 line-clamp-1">
                {{ item.product?.name ?? `商品 #${item.product_id}` }}
              </p>
              <p class="mt-1 text-[11.5px] text-accent">
                {{ item.invalid_reason ?? '商品已失效' }}
              </p>
            </div>
            <span class="text-xs text-ink-4 tnum shrink-0">×{{ item.quantity }}</span>
            <button
              class="btn btn-ghost btn-sm text-ink-3 shrink-0"
              @click="askRemove(item)"
            >
              移除
            </button>
          </li>
        </ul>
      </section>

      <!-- ================= 结算栏 ================= -->
      <div class="sticky bottom-0 mt-10 -mx-6 px-6 border-t border-rule bg-paper/95 backdrop-blur-md">
        <div class="py-4 flex flex-wrap items-center gap-x-6 gap-y-3">
          <label class="flex items-center gap-2 text-sm text-ink-2 cursor-pointer select-none">
            <input
              type="checkbox"
              class="accent-accent w-4 h-4 cursor-pointer"
              :checked="cartStore.allSelected"
              @change="toggleSelectAll"
            />
            全选
          </label>

          <span class="text-sm text-ink-3">
            已选 <span class="text-ink tnum">{{ selectedCount }}</span> 件
          </span>

          <div class="ml-auto flex items-center gap-5">
            <div class="flex items-baseline gap-2">
              <span class="text-sm text-ink-3">合计</span>
              <MoneyText :value="cartStore.summary.total_amount" size="lg" accent />
            </div>
            <button
              class="btn btn-accent btn-lg"
              :disabled="selectedCount === 0"
              @click="goCheckout"
            >
              去结算
            </button>
          </div>
        </div>
      </div>
    </template>

    <ConfirmDialog
      :open="removeOpen"
      title="移除这件商品？"
      :description="removeTarget?.product?.name ? `「${removeTarget.product.name}」将从购物车中移除。` : '该商品将从购物车中移除。'"
      confirm-text="移除"
      danger
      :loading="removing"
      @confirm="confirmRemove"
      @cancel="removeOpen = false"
    />

    <ConfirmDialog
      :open="clearInvalidOpen"
      title="清空失效商品？"
      :description="`将移除全部 ${invalidItems.length} 件已失效的商品，此操作不可撤销。`"
      confirm-text="全部清空"
      danger
      :loading="removing"
      @confirm="confirmClearInvalid"
      @cancel="clearInvalidOpen = false"
    />
  </div>
</template>
