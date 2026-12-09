<script setup lang="ts">
/**
 * 订单管理。
 *
 * 明细展开选了「行内展开」而不是模态：
 * 后台最常见的动作是「连着核对好几单的收货信息」，
 * 模态每次都要开关、还会遮住列表上下文；行内展开可以一次展开多单并排看。
 *
 * ⚠️ 数据限制：Order 类型里没有下单用户字段（只有 address_snapshot），
 * 所以「用户」一列展示的是收货人，用手机号做区分。
 */
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError, adminApi } from '@/api'
import type { Order, OrderStatus } from '@/types'
import StatusTag from '@/components/StatusTag.vue'
import MoneyText from '@/components/MoneyText.vue'
import Pagination from '@/components/Pagination.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import EmptyState from '@/components/EmptyState.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import AppImage from '@/components/AppImage.vue'
import { ORDER_STATUS, formatDateTime, maskPhone } from '@/utils/format'
import type { StatusStyle } from '@/utils/format'
import { toast } from '@/utils/toast'

const statusEntries = Object.entries(ORDER_STATUS) as Array<[OrderStatus, StatusStyle]>

const route = useRoute()

const filters = ref<{ status: OrderStatus | ''; orderNo: string }>({ status: '', orderNo: '' })

const page = ref(1)
const size = ref(10)
const list = ref<Order[]>([])
const total = ref(0)
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await adminApi.listOrders({
      page: page.value,
      size: size.value,
      status: filters.value.status === '' ? undefined : filters.value.status,
      order_no: filters.value.orderNo.trim() || undefined,
    })
    list.value = res.items
    total.value = res.total
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载订单失败')
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function changePage(p: number) {
  page.value = p
  load()
}

/* ------------------------------------------------------------
   明细展开
   ------------------------------------------------------------ */

/** 用数组存展开的订单 id，允许同时展开多单对比 */
const expandedIds = ref<number[]>([])

function isExpanded(id: number): boolean {
  return expandedIds.value.includes(id)
}

function toggleExpand(id: number) {
  const i = expandedIds.value.indexOf(id)
  if (i >= 0) expandedIds.value.splice(i, 1)
  else expandedIds.value.push(id)
}

function itemCount(order: Order): number {
  return order.items.reduce((s, it) => s + it.quantity, 0)
}

/* ------------------------------------------------------------
   发货
   ------------------------------------------------------------ */

const shipTarget = ref<Order | null>(null)
const shipping = ref(false)

async function confirmShip() {
  if (!shipTarget.value) return
  shipping.value = true
  try {
    await adminApi.shipOrder(shipTarget.value.order_no)
    toast.success('订单已发货')
    shipTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '发货失败')
  } finally {
    shipping.value = false
  }
}

onMounted(() => {
  // 看板的待处理卡片会带 ?status=paid 跳进来，这里接住它，
  // 否则用户点进来还要自己再选一次状态
  const q = route.query.status
  if (typeof q === 'string' && q in ORDER_STATUS) {
    filters.value.status = q as OrderStatus
  }
  load()
})
</script>

<template>
  <div class="space-y-5">
    <!-- ---------- 筛选栏 ---------- -->
    <div class="flex flex-wrap items-end gap-3">
      <div class="w-full sm:w-40">
        <label class="field-label">订单状态</label>
        <select v-model="filters.status" class="field field-boxed">
          <option value="">全部状态</option>
          <option v-for="[key, style] in statusEntries" :key="key" :value="key">
            {{ style.label }}
          </option>
        </select>
      </div>

      <div class="w-full sm:w-64">
        <label class="field-label">订单号</label>
        <input
          v-model="filters.orderNo"
          class="field field-boxed tnum"
          type="text"
          placeholder="输入订单号片段"
          @keyup.enter="applyFilters"
        />
      </div>

      <button class="btn btn-outline" @click="applyFilters">查询</button>
    </div>

    <!-- ---------- 表格 ---------- -->
    <div class="card overflow-x-auto">
      <LoadingBlock v-if="loading" variant="row" :count="6" />

      <EmptyState
        v-else-if="!list.length"
        title="没有匹配的订单"
        description="调整状态或订单号再试一次。"
      />

      <table v-else class="table min-w-[960px]">
        <thead>
          <tr>
            <th>订单号</th>
            <th>用户</th>
            <th class="w-20">商品数</th>
            <th class="w-28">金额</th>
            <th class="w-24">状态</th>
            <th class="w-40">下单时间</th>
            <th class="w-40">操作</th>
          </tr>
        </thead>

        <tbody>
          <template v-for="order in list" :key="order.id">
            <tr>
              <!-- 待发货（paid）用左侧 accent 竖线提示：这是唯一需要后台动手的状态 -->
              <td
                class="border-l-2"
                :class="order.status === 'paid' ? 'border-l-accent' : 'border-l-transparent'"
              >
                <button
                  class="tnum text-left hover:text-accent transition-colors"
                  @click="toggleExpand(order.id)"
                >
                  {{ order.order_no }}
                </button>
              </td>

              <td>
                <p class="text-sm">{{ order.address_snapshot.receiver_name }}</p>
                <p class="mt-0.5 text-xs text-ink-3 tnum">
                  {{ maskPhone(order.address_snapshot.receiver_phone) }}
                </p>
              </td>

              <td class="tnum text-ink-2">{{ itemCount(order) }}</td>

              <td>
                <MoneyText :value="order.pay_amount" size="sm" />
              </td>

              <td>
                <StatusTag :status="ORDER_STATUS[order.status]" />
              </td>

              <td class="tnum text-xs text-ink-3">{{ formatDateTime(order.created_at) }}</td>

              <td>
                <div class="flex items-center gap-1">
                  <button class="btn btn-ghost btn-sm" @click="toggleExpand(order.id)">
                    {{ isExpanded(order.id) ? '收起' : '详情' }}
                  </button>
                  <!-- 只有已支付可以发货，其余状态直接禁用，避免点了才报错 -->
                  <button
                    class="btn btn-ghost btn-sm"
                    :class="order.status === 'paid' ? 'text-accent' : ''"
                    :disabled="order.status !== 'paid'"
                    :title="order.status === 'paid' ? '标记为已发货' : '仅已支付订单可发货'"
                    @click="shipTarget = order"
                  >
                    发货
                  </button>
                </div>
              </td>
            </tr>

            <!-- 展开行：收货地址快照 + 商品清单 -->
            <tr v-if="isExpanded(order.id)" class="bg-paper-2">
              <!-- 展开行的下边框要重一点，明确这是「一组」的开始。
                   直接写 inline style：.table tbody td 的优先级高于工具类 -->
              <td colspan="7" style="border-bottom-color: var(--color-rule-strong)">
                <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 py-1">
                  <!-- 地址快照 -->
                  <div>
                    <p class="eyebrow mb-2">收货地址快照</p>
                    <div class="text-sm leading-relaxed text-ink-2">
                      <p>
                        {{ order.address_snapshot.receiver_name }}
                        <span class="tnum text-ink-3 ml-1">{{ order.address_snapshot.receiver_phone }}</span>
                      </p>
                      <p class="mt-1 text-xs text-ink-3">
                        {{ order.address_snapshot.province }}{{ order.address_snapshot.city
                        }}{{ order.address_snapshot.district }}
                      </p>
                      <p class="text-xs text-ink-3">{{ order.address_snapshot.detail }}</p>
                    </div>
                    <dl class="mt-4 text-xs text-ink-3 space-y-1">
                      <div class="flex justify-between">
                        <dt>商品合计</dt>
                        <dd><MoneyText :value="order.total_amount" size="sm" /></dd>
                      </div>
                      <div class="flex justify-between">
                        <dt>优惠</dt>
                        <dd class="flex items-center gap-0.5">
                          <span>-</span><MoneyText :value="order.discount_amount" size="sm" />
                        </dd>
                      </div>
                      <div class="flex justify-between">
                        <dt>运费</dt>
                        <dd><MoneyText :value="order.freight_amount" size="sm" /></dd>
                      </div>
                    </dl>
                  </div>

                  <!-- 商品清单 -->
                  <div class="lg:col-span-2">
                    <p class="eyebrow mb-2">商品清单</p>
                    <table class="table">
                      <thead>
                        <tr>
                          <th class="w-12">图</th>
                          <th>商品</th>
                          <th class="w-24">单价</th>
                          <th class="w-16">数量</th>
                          <th class="w-24">小计</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="it in order.items" :key="it.id">
                          <td>
                            <AppImage
                              :src="it.product_image"
                              :seed="it.product_name"
                              aspect="none"
                              class="w-9 h-9"
                            />
                          </td>
                          <td class="text-sm">{{ it.product_name }}</td>
                          <td class="tnum text-ink-2 text-sm">
                            <MoneyText :value="it.price" size="sm" />
                          </td>
                          <td class="tnum text-ink-2">{{ it.quantity }}</td>
                          <td>
                            <MoneyText :value="it.subtotal" size="sm" />
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <Pagination
      v-if="!loading && total > 0"
      :page="page"
      :size="size"
      :total="total"
      @change="changePage"
    />

    <!-- ---------- 发货确认 ---------- -->
    <ConfirmDialog
      :open="shipTarget !== null"
      title="确认发货"
      :description="`订单 ${shipTarget?.order_no ?? ''} 将标记为已发货，用户端会看到物流状态更新。`"
      confirm-text="标记已发货"
      :loading="shipping"
      @confirm="confirmShip"
      @cancel="shipTarget = null"
    />
  </div>
</template>
