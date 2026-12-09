<script setup lang="ts">
/**
 * 订单详情。
 *
 * 两个教学点在这里体现：
 * 1. 商品清单用的是 order.items 的快照字段（product_name / price），
 *    不是去查商品接口 —— 商品改名改价不能影响已生成的订单。
 * 2. 收货地址用 address_snapshot，同理是下单那一刻的副本。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, orderApi } from '@/api'
import type { Order } from '@/types'
import { toast } from '@/utils/toast'
import AppImage from '@/components/AppImage.vue'
import MoneyText from '@/components/MoneyText.vue'
import EmptyState from '@/components/EmptyState.vue'
import StatusTag from '@/components/StatusTag.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { ORDER_STATUS, formatCountdown, formatDateTime, formatMoney, toCents } from '@/utils/format'

const route = useRoute()
const router = useRouter()

const orderNo = computed(() => String(route.params.orderNo ?? ''))

const order = ref<Order | null>(null)
const loading = ref(true)
const notFound = ref(false)

async function load() {
  loading.value = true
  notFound.value = false
  try {
    order.value = await orderApi.detail(orderNo.value)
    // 换订单后重置已提示记录，否则新订单超时不会提示
    notified.value = false
  } catch (err) {
    if (err instanceof ApiError && (err.code === 4001 || err.status === 404)) {
      // 订单不存在不是"错误"，是一个正常的空状态，不该弹红色 toast
      notFound.value = true
      order.value = null
    } else {
      toast.error(err instanceof ApiError ? err.message : '加载订单失败')
    }
  } finally {
    loading.value = false
  }
}

/* ---------- 倒计时 ---------- */
const now = ref(Date.now())
const notified = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

function tick() {
  now.value = Date.now()
  if (
    order.value?.status === 'pending' &&
    order.value.expires_at &&
    remainingMs.value <= 0 &&
    !notified.value
  ) {
    notified.value = true
    toast.info('支付时间已到，订单可能已被自动取消')
    void load()
  }
}

onMounted(() => {
  void load()
  timer = setInterval(tick, 1000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})

const remainingMs = computed(() => {
  const exp = order.value?.expires_at
  if (!exp) return 0
  return Math.max(0, new Date(exp).getTime() - now.value)
})

const countdownText = computed(() => formatCountdown(remainingMs.value))

/* ---------- 时间轴 ---------- */
interface TimelineNode {
  key: string
  label: string
  time: string | null
  done: boolean
  danger?: boolean
}

const timeline = computed<TimelineNode[]>(() => {
  const o = order.value
  if (!o) return []

  const nodes: TimelineNode[] = [
    { key: 'created', label: '提交订单', time: o.created_at, done: true },
    { key: 'paid', label: '支付完成', time: o.paid_at, done: Boolean(o.paid_at) },
    { key: 'shipped', label: '商品发出', time: o.shipped_at, done: Boolean(o.shipped_at) },
    { key: 'finished', label: '交易完成', time: o.finished_at, done: Boolean(o.finished_at) },
  ]

  if (o.status === 'canceled') {
    nodes.push({
      key: 'canceled',
      label: '订单已取消',
      time: o.canceled_at,
      done: true,
      danger: true,
    })
  }
  return nodes
})

/* ---------- 金额 ---------- */
const hasDiscount = computed(() => toCents(order.value?.discount_amount) > 0)
const freeFreight = computed(() => toCents(order.value?.freight_amount) === 0)

const itemCount = computed(
  () => order.value?.items.reduce((s, it) => s + it.quantity, 0) ?? 0,
)

function fullAddress(): string {
  const a = order.value?.address_snapshot
  if (!a) return ''
  return `${a.province}${a.city}${a.district}${a.detail}`
}

/* ---------- 操作 ---------- */
const acting = ref(false)
const cancelOpen = ref(false)
const receiveOpen = ref(false)

async function pay() {
  const current = order.value
  if (!current) return

  acting.value = true
  try {
    order.value = await orderApi.pay(current.order_no)
    toast.success('支付成功')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '支付失败')
    // 状态可能已被后端改变（比如已超时取消），重新拉一次保证界面真实
    await load()
  } finally {
    acting.value = false
  }
}

async function doCancel() {
  const current = order.value
  if (!current) return

  acting.value = true
  try {
    order.value = await orderApi.cancel(current.order_no)
    cancelOpen.value = false
    toast.success('订单已取消')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '取消失败')
  } finally {
    acting.value = false
  }
}

async function doReceive() {
  const current = order.value
  if (!current) return

  acting.value = true
  try {
    order.value = await orderApi.confirm(current.order_no)
    receiveOpen.value = false
    toast.success('已确认收货')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '确认收货失败')
  } finally {
    acting.value = false
  }
}

async function copyOrderNo() {
  const current = order.value
  if (!current) return

  // 非 HTTPS / 旧浏览器里 clipboard 可能不存在，直接给降级提示而不是静默失败
  if (!navigator.clipboard) {
    toast.error('当前浏览器不支持自动复制，请手动选择')
    return
  }
  try {
    await navigator.clipboard.writeText(current.order_no)
    toast.success('订单号已复制')
  } catch {
    toast.error('复制失败，请手动选择')
  }
}
</script>

<template>
  <div class="mx-auto max-w-[960px] px-6 py-10 md:py-14">
    <button class="text-sm text-ink-3 hover:text-ink transition-colors" @click="router.back()">
      ← 返回
    </button>

    <LoadingBlock v-if="loading" variant="text" :count="6" class="mt-6" />

    <!-- 404：订单不存在是正常空状态，不该白屏 -->
    <EmptyState
      v-else-if="notFound"
      glyph="○"
      title="订单不存在"
      description="该订单可能已被删除，或者链接有误。"
      action-text="返回订单列表"
      @action="router.push({ name: 'orders' })"
    />

    <template v-else-if="order">
      <!-- 标题区 -->
      <header class="mt-6 flex items-start justify-between gap-6 flex-wrap">
        <div>
          <p class="eyebrow">Order Detail</p>
          <div class="mt-2 flex items-center gap-3 flex-wrap">
            <h1 class="font-display text-xl font-semibold tnum tracking-[-0.01em]">
              {{ order.order_no }}
            </h1>
            <button
              class="text-xs text-ink-3 hover:text-accent transition-colors"
              @click="copyOrderNo"
            >
              复制
            </button>
          </div>
          <p class="mt-1.5 text-sm text-ink-3 tnum">
            下单时间 {{ formatDateTime(order.created_at) }}
          </p>
        </div>
        <StatusTag :status="ORDER_STATUS[order.status]" />
      </header>

      <!-- 待支付倒计时横幅 -->
      <div
        v-if="order.status === 'pending' && order.expires_at"
        class="mt-6 bg-accent-soft border border-accent/25 px-5 py-4 rounded-[2px] flex items-center gap-3"
      >
        <span class="live-dot shrink-0" />
        <p class="text-sm text-accent">
          请在
          <span class="tnum font-display text-base font-semibold">{{ countdownText }}</span>
          内完成支付，超时订单将自动取消
        </p>
      </div>

      <div class="mt-8 grid gap-6 lg:grid-cols-[1fr_320px] lg:items-start">
        <div class="space-y-6">
          <!-- 商品清单 -->
          <section class="card">
            <div class="px-5 py-4 border-b border-rule flex items-center justify-between gap-4">
              <h2 class="font-display text-base font-semibold tracking-[-0.01em]">商品清单</h2>
              <span class="text-xs text-ink-3 tnum">共 {{ itemCount }} 件</span>
            </div>

            <div class="px-5 py-3 bg-paper-2 border-b border-rule">
              <p class="text-xs text-ink-3 leading-relaxed">
                以下名称与单价是下单时的价格快照，商品后续调价不影响本订单的结算金额。
              </p>
            </div>

            <div class="overflow-x-auto">
              <table class="table">
                <thead>
                  <tr>
                    <th>商品</th>
                    <th class="text-right">单价</th>
                    <th class="text-right">数量</th>
                    <th class="text-right">小计</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="it in order.items" :key="it.id">
                    <td>
                      <div class="flex items-center gap-3 min-w-[180px]">
                        <div class="w-12 shrink-0">
                          <AppImage
                            :src="it.product_image"
                            :seed="it.product_name"
                            :alt="it.product_name"
                            aspect="square"
                          />
                        </div>
                        <span class="text-sm truncate">{{ it.product_name }}</span>
                      </div>
                    </td>
                    <td class="text-right tnum whitespace-nowrap">
                      ¥{{ formatMoney(it.price) }}
                    </td>
                    <td class="text-right tnum">×{{ it.quantity }}</td>
                    <td class="text-right tnum whitespace-nowrap">
                      ¥{{ formatMoney(it.subtotal) }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <!-- 收货地址（快照） -->
          <section class="card p-5">
            <h2 class="font-display text-base font-semibold tracking-[-0.01em]">收货信息</h2>
            <div class="mt-3 text-sm leading-relaxed">
              <p>
                <span class="text-ink">{{ order.address_snapshot.receiver_name }}</span>
                <span class="ml-3 text-ink-2 tnum">
                  {{ order.address_snapshot.receiver_phone }}
                </span>
              </p>
              <p class="mt-1 text-ink-2">{{ fullAddress() }}</p>
            </div>
            <p class="mt-3 text-xs text-ink-4">
              该地址为下单时的快照，之后修改收货地址不会影响本订单。
            </p>
          </section>
        </div>

        <!-- 侧栏：时间轴 + 金额 + 操作 -->
        <aside class="space-y-6">
          <section class="card p-5">
            <h2 class="font-display text-base font-semibold tracking-[-0.01em]">订单进度</h2>

            <ol class="relative mt-5 space-y-6">
              <span class="absolute left-[4px] top-2 bottom-2 w-px bg-rule" aria-hidden="true" />
              <li v-for="n in timeline" :key="n.key" class="relative pl-7">
                <span
                  class="absolute left-0 top-1 w-[9px] h-[9px] border"
                  :class="
                    n.danger
                      ? 'bg-accent border-accent'
                      : n.done
                        ? 'bg-ink border-ink'
                        : 'bg-paper border-rule-strong'
                  "
                />
                <p class="text-sm" :class="n.done ? 'text-ink' : 'text-ink-3'">{{ n.label }}</p>
                <p class="mt-0.5 text-xs text-ink-3 tnum">
                  {{ n.time ? formatDateTime(n.time) : '—' }}
                </p>
              </li>
            </ol>

            <p v-if="order.cancel_reason" class="mt-4 pt-4 border-t border-rule text-xs text-ink-3">
              取消原因：{{ order.cancel_reason }}
            </p>
          </section>

          <section class="card p-5">
            <h2 class="font-display text-base font-semibold tracking-[-0.01em]">金额明细</h2>

            <dl class="mt-4 space-y-2.5 text-sm">
              <div class="flex items-center justify-between">
                <dt class="text-ink-3">商品总额</dt>
                <dd class="tnum">¥{{ formatMoney(order.total_amount) }}</dd>
              </div>
              <div v-if="hasDiscount" class="flex items-center justify-between">
                <dt class="text-ink-3">优惠</dt>
                <dd class="tnum text-accent">-¥{{ formatMoney(order.discount_amount) }}</dd>
              </div>
              <div class="flex items-center justify-between">
                <dt class="text-ink-3">运费</dt>
                <dd class="tnum">
                  {{ freeFreight ? '免运费' : `¥${formatMoney(order.freight_amount)}` }}
                </dd>
              </div>
            </dl>

            <hr class="rule my-4" />

            <div class="flex items-end justify-between">
              <span class="text-sm text-ink-2">实付金额</span>
              <MoneyText :value="order.pay_amount" size="xl" accent />
            </div>
          </section>

          <!-- 操作区：按状态给不同按钮 -->
          <section class="flex flex-col gap-2">
            <template v-if="order.status === 'pending'">
              <button class="btn btn-accent btn-block" :disabled="acting" @click="pay">
                {{ acting ? '处理中…' : '去支付' }}
              </button>
              <button class="btn btn-outline btn-block" :disabled="acting" @click="cancelOpen = true">
                取消订单
              </button>
            </template>

            <template v-else-if="order.status === 'paid'">
              <p class="text-sm text-ink-3 text-center">商家正在备货，请耐心等待发货。</p>
            </template>

            <template v-else-if="order.status === 'shipped'">
              <button class="btn btn-primary btn-block" :disabled="acting" @click="receiveOpen = true">
                确认收货
              </button>
            </template>

            <template v-else-if="order.status === 'finished'">
              <button class="btn btn-outline btn-block" @click="router.push({ name: 'orders' })">
                再次购买
              </button>
            </template>

            <button class="btn btn-ghost btn-block" @click="router.push({ name: 'orders' })">
              返回订单列表
            </button>
          </section>
        </aside>
      </div>

      <ConfirmDialog
        :open="cancelOpen"
        title="取消订单"
        :description="`确定取消订单 ${order.order_no} 吗？取消后库存与优惠券会退回。`"
        confirm-text="确定取消"
        danger
        :loading="acting"
        @confirm="doCancel"
        @cancel="cancelOpen = false"
      />

      <ConfirmDialog
        :open="receiveOpen"
        title="确认收货"
        description="请确认已收到商品且检查无误，确认后订单将完成。"
        confirm-text="确认收货"
        :loading="acting"
        @confirm="doReceive"
        @cancel="receiveOpen = false"
      />
    </template>
  </div>
</template>
