import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { cartApi } from '@/api'
import type { CartItem, CartSummary } from '@/types'

const EMPTY: CartSummary = {
  items: [],
  count: 0,
  selected_count: 0,
  total_amount: '0.00',
  pay_amount: '0.00',
}

export const useCartStore = defineStore('cart', () => {
  const summary = ref<CartSummary>({ ...EMPTY })
  const loading = ref(false)

  const items = computed<CartItem[]>(() => summary.value.items)
  /** 购物车角标数量 */
  const count = computed(() => summary.value.count)
  const selectedItems = computed(() => summary.value.items.filter((i) => i.selected && !i.invalid))
  const allSelected = computed(
    () => summary.value.items.some((i) => !i.invalid) &&
      summary.value.items.filter((i) => !i.invalid).every((i) => i.selected),
  )

  function set(next: CartSummary) {
    summary.value = next
  }

  async function load() {
    loading.value = true
    try {
      set(await cartApi.get())
    } finally {
      loading.value = false
    }
  }

  function reset() {
    summary.value = { ...EMPTY }
  }

  async function add(productId: number, quantity = 1) {
    set(await cartApi.add(productId, quantity))
  }

  async function updateQuantity(productId: number, quantity: number) {
    set(await cartApi.update(productId, { quantity }))
  }

  async function toggleSelected(productId: number, selected: boolean) {
    set(await cartApi.update(productId, { selected }))
  }

  async function remove(productId: number) {
    set(await cartApi.remove(productId))
  }

  async function clear() {
    set(await cartApi.clear())
  }

  async function selectAll(selected: boolean) {
    set(await cartApi.selectAll(selected))
  }

  /** 下单成功后本地同步移除，省一次请求 */
  function removeMany(productIds: number[]) {
    const rest = summary.value.items.filter((i) => !productIds.includes(i.product_id))
    set({
      ...summary.value,
      items: rest,
      count: rest.filter((i) => !i.invalid).reduce((s, i) => s + i.quantity, 0),
      selected_count: 0,
    })
  }

  return {
    summary,
    items,
    count,
    loading,
    selectedItems,
    allSelected,
    load,
    reset,
    add,
    updateQuantity,
    toggleSelected,
    remove,
    clear,
    selectAll,
    removeMany,
  }
})
