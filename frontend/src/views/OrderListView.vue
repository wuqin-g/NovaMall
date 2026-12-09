<script setup lang="ts">
/**
 * 我的订单列表。
 *
 * 倒计时用「一个全局 ticker + 每个订单各自计算剩余时间」的写法，
 * 而不是每个待支付订单起一个 setInterval。订单多起来时前者只有一个
 * 定时器，后者会有 N 个；而且前者在 onUnmounted 里只需清一次。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, orderApi } from '@/api'
import type { Order, OrderStatus } from '@/types'
import { toast } from '@/utils/toast'
import AppImage from '@/components/AppImage.vue'
import MoneyText from '@/components/MoneyText.vue'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import StatusTag from '@/components/StatusTag.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { ORDER_STATUS, formatCountdown, formatDateTime } from '@/utils/format'

const router = useRouter()

const orders = ref<Order[]>([])
const total = ref(0)
const page = ref(1)
const size = 5
const loading = ref(true)

type TabValue = OrderStatus | 'all'
const activeTab = ref<TabValue>('all')

/** tab 顺序直接由 ORDER_STATUS 的键顺序决定，避免手写两处不一致 */
const tabs: Array<{ value: TabValue; label: string }> = [
  { value: 'all', label: '全部' },
  ...(Object.keys(ORDER_STATUS) as OrderStatus[]).map((s) => ({
    value: s,
    label: ORDER_STATUS[s].label,
  })),
]

async function load() {
  loading.value = true
  try {
    const res = await orderApi.list({
      page: page.value,
      size,
      status: activeTab.value === 'all' ? undefined : activeTab.value,
    })
    orders.value = res.items
    total.value = res.total
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载订单失败')
  } finally {
    loading.value = false
  }
}

/* ---------- 倒计时 ---------- */
const now = ref(Date.now())
/** 已经提示过超时的订单号，避免每秒重复弹提示 */
const notified = new Set<string>()

let timer: ReturnType<typeof setInterval> | undefined

function tick() {
  now.value = Date.now()

  // 归零的待支付订单：提示一次并刷新列表（后端可能已自动取消）
  let expired = false
  for (const o of orders.value) {
    if (o.status !== 'pending' || !o.expires_at) continue
    if (remainingOf(o) <= 0 && !notified.has(o.order_no)) {
      notified.add(o.order_no)
      toast.info(`订单 ${o.order_no} 支付已超时`)
      expired = true
    }
  }
  // 同一秒可能有多个订单一起到期，只刷新一次
  if (expired) void load()
}

onMounted(() => {
  void load()
  timer = setInterval(tick, 1000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})

function remainingOf(o: Order): number {
  if (!o.expires_at) return 0
  return Math.max(0, new Date(o.expires_at).getTime() - now.value)
}

/* ---------- 操作 ---------- */
const acting = ref(false)
const cancelTarget = ref<Order | null>(null)
const receiveTarget = ref<Order | null>(null)

async function pay(o: Order) {
  acting.value = true
  try {
    await orderApi.pay(o.order_no)
    toast.success('支付成功')
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '支付失败')
  } finally {
    acting.value = false
  }
}

async function confirmCancel() {
  const target = cancelTarget.value
  if (!target) return

  acting.value = true
  try {
    await orderApi.cancel(target.order_no)
    toast.success('订单已取消')
    cancelTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '取消失败')
  } finally {
    acting.value = false
  }
}

async function confirmReceive() {
  const target = receiveTarget.value
  if (!target) return

  acting.value = true
  try {
    await orderApi.confirm(target.order_no)
    toast.success('已确认收货')
    receiveTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '确认收货失败')
  } finally {
    acting.value = false
  }
}

function switchTab(v: TabValue) {
  if (activeTab.value === v) return
  activeTab.value = v
  page.value = 1
  void load()
}

function changePage(p: number) {
  page.value = p
  void load()
}

function goDetail(o: Order) {
  void router.push({ name: 'order-detail', params: { orderNo: o.order_no } })
}

const totalItems = computed(() =>
  orders.value.reduce((sum, o) => sum + o.items.reduce((s, it) => s + it.quantity, 0), 0),
)
</script>

<template>
  <div class="mx-auto max-w-[960px] px-6 py-10 md:py-14">
    <p class="eyebrow">Orders</p>
    <h1 class="section-title mt-2">我的订单</h1>

    <!-- 状态筛选 -->
    <div class="mt-6 border-b border-rule flex gap-1 overflow-x-auto">
      <button
        v-for="t in tabs"
        :key="t.value"
        class="px-4 py-3 text-sm whitespace-nowrap border-b-2 -mb-px transition-colors"
        :class="
          activeTab === t.value
            ? 'border-accent text-ink font-medium'
            : 'border-transparent text-ink-3 hover:text-ink'
        "
        @click="switchTab(t.value)"
      >
        {{ t.label }}
      </button>
    </div>

    <div class="mt-6">
      <LoadingBlock v-if="loading" variant="row" :count="3" />

      <EmptyState
        v-else-if="orders.length === 0"
        glyph="○"
        title="还没有相关订单"
        description="逛一逛，把心仪的商品带回家。"
        action-text="去逛逛"
        @action="router.push({ name: 'products' })"
      />

      <div v-else class="space-y-4">
        <article v-for="o in orders" :key="o.id" class="card overflow-hidden">
          <!-- 订单头 -->
          <header
            class="px-5 py-3 bg-paper-2 border-b border-rule flex items-center justify-between gap-4 flex-wrap"
          >
            <div class="flex items-center gap-4 text-xs">
              <span class="tnum text-ink-2">{{ o.order_no }}</span>
              <span class="text-ink-3 tnum">{{ formatDateTime(o.created_at) }}</span>
            </div>
            <StatusTag :status="ORDER_STATUS[o.status]" />
          </header>

          <!-- 商品缩略图 -->
          <div class="p-5 flex items-center gap-4">
            <div class="flex gap-3 overflow-hidden">
              <div v-for="it in o.items.slice(0, 3)" :key="it.id" class="w-14 shrink-0">
                <AppImage
                  :src="it.product_image"
                  :seed="it.product_name"
                  :alt="it.product_name"
                  aspect="square"
                />
              </div>
              <div
                v-if="o.items.length > 3"
                class="w-14 h-14 shrink-0 flex items-center justify-center bg-paper-3 text-xs text-ink-2 tnum"
              >
                +{{ o.items.length - 3 }}
              </div>
            </div>

            <div class="flex-1 min-w-0 hidden sm:block">
              <p class="text-sm text-ink-2 truncate">{{ o.items[0]?.product_name }}</p>
              <p v-if="o.items.length > 1" class="mt-1 text-xs text-ink-3">
                等 {{ o.items.length }} 种商品
              </p>
            </div>

            <div class="text-right shrink-0">
              <p class="text-xs text-ink-3">实付</p>
              <MoneyText :value="o.pay_amount" size="lg" accent />
            </div>
          </div>

          <!-- 操作区 -->
          <footer
            class="px-5 py-3 border-t border-rule flex items-center justify-between gap-3 flex-wrap"
          >
            <div class="text-xs">
              <span
                v-if="o.status === 'pending' && o.expires_at"
                class="inline-flex items-center gap-2 text-accent"
              >
                <span class="live-dot" />
                剩余
                <span class="tnum font-display text-sm">{{ formatCountdown(remainingOf(o)) }}</span>
              </span>
              <span v-else-if="o.status === 'canceled'" class="text-ink-3">
                取消原因：{{ o.cancel_reason || '—' }}
              </span>
              <span v-else-if="o.status === 'paid'" class="text-ink-3">商家正在备货，请耐心等待</span>
              <span v-else-if="o.status === 'shipped'" class="text-ink-3">商品已发出，注意查收</span>
              <span v-else class="text-ink-3">交易已完成，感谢惠顾</span>
            </div>

            <div class="flex items-center gap-2">
              <template v-if="o.status === 'pending'">
                <button class="btn btn-ghost btn-sm" :disabled="acting" @click="cancelTarget = o">
                  取消订单
                </button>
                <button class="btn btn-accent btn-sm" :disabled="acting" @click="pay(o)">
                  去支付
                </button>
              </template>

              <template v-else-if="o.status === 'shipped'">
                <button class="btn btn-outline btn-sm" @click="goDetail(o)">查看详情</button>
                <button class="btn btn-primary btn-sm" :disabled="acting" @click="receiveTarget = o">
                  确认收货
                </button>
              </template>

              <template v-else-if="o.status === 'finished'">
                <button class="btn btn-outline btn-sm" @click="goDetail(o)">查看详情</button>
                <button class="btn btn-ghost btn-sm" @click="goDetail(o)">评价</button>
              </template>

              <template v-else>
                <button class="btn btn-outline btn-sm" @click="goDetail(o)">查看详情</button>
              </template>
            </div>
          </footer>
        </article>
      </div>

      <div v-if="!loading && total > size" class="mt-8">
        <Pagination :page="page" :size="size" :total="total" @change="changePage" />
      </div>
    </div>

    <ConfirmDialog
      :open="cancelTarget !== null"
      title="取消订单"
      :description="
        cancelTarget
          ? `确定取消订单 ${cancelTarget.order_no} 吗？取消后库存与优惠券会退回。`
          : ''
      "
      confirm-text="确定取消"
      danger
      :loading="acting"
      @confirm="confirmCancel"
      @cancel="cancelTarget = null"
    />

    <ConfirmDialog
      :open="receiveTarget !== null"
      title="确认收货"
      description="请确认已收到商品且检查无误，确认后订单将完成。"
      confirm-text="确认收货"
      :loading="acting"
      @confirm="confirmReceive"
      @cancel="receiveTarget = null"
    />

    <p v-if="!loading && orders.length > 0" class="mt-6 text-xs text-ink-4 text-center">
      本页共 {{ orders.length }} 笔订单 · {{ totalItems }} 件商品
    </p>
  </div>
</template>
