<script setup lang="ts">
/**
 * 结算页。
 *
 * 金额一律以后端 preview 的结果为准：切换地址或优惠券都会重新调 preview，
 * 前端不做任何加减法。运费、满减、最优券的推荐逻辑都在后端，
 * 前端自己算一遍只会和服务端对不上。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, orderApi, userApi } from '@/api'
import AppImage from '@/components/AppImage.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import MoneyText from '@/components/MoneyText.vue'
import { useCartStore } from '@/stores/cart'
import { toast } from '@/utils/toast'
import { couponConditionText, couponValueText, formatDate } from '@/utils/format'
import type { Address, OrderPreview } from '@/types'

const router = useRouter()
const cartStore = useCartStore()

const addresses = ref<Address[]>([])
const addressId = ref<number | null>(null)
const addressOpen = ref(false)

const preview = ref<OrderPreview | null>(null)
const previewLoading = ref(false)
const previewError = ref('')

const couponId = ref<number | null>(null)
/**
 * 用户是否【显式】选过券。
 *
 * 这个标记区分了两种"没选券"：
 *   · 没动过（false）→ 请求里不带 coupon_id，让后端自动推荐最省的那张
 *   · 显式选了"不使用"（true + couponId=null）→ 传 coupon_id: null，后端不做任何抵扣
 *
 * 少了这个区分，用户在结算页想暂时不用券就没法表达（后端会一直把最优券算进去）。
 */
const couponChosen = ref(false)
const couponOpen = ref(false)
const remark = ref('')
const submitting = ref(false)

/** 勾选中的购物车条目 —— 结算的就是这些 */
const selectedItems = computed(() => cartStore.selectedItems)
const cartItemIds = computed(() => selectedItems.value.map((i) => i.product_id))
const currentAddress = computed(
  () => addresses.value.find((a) => a.id === addressId.value) ?? null,
)
const chosenCoupon = computed(() => {
  const list = preview.value?.available_coupons ?? []
  return list.find((c) => c.id === couponId.value) ?? null
})

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

async function loadPreview(): Promise<void> {
  if (addressId.value === null || cartItemIds.value.length === 0) return
  previewLoading.value = true
  previewError.value = ''
  try {
    const res = await orderApi.preview({
      address_id: addressId.value,
      cart_item_ids: cartItemIds.value,
      // 没显式选过就整个字段都不传（后端据此走"自动推荐最优券"）
      ...(couponChosen.value ? { coupon_id: couponId.value } : {}),
    })
    preview.value = res
    // 服务端会回填它实际选用的券（首次进来就是推荐的那张）
    couponId.value = res.coupon_id
  } catch (e) {
    previewError.value = errMsg(e)
    toast.error(previewError.value)
  } finally {
    previewLoading.value = false
  }
}

function selectAddress(a: Address): void {
  if (a.id === addressId.value) {
    addressOpen.value = false
    return
  }
  addressId.value = a.id
  addressOpen.value = false
  loadPreview()
}

function selectCoupon(id: number | null): void {
  couponId.value = id
  couponChosen.value = true
  couponOpen.value = false
  loadPreview()
}

async function submit(): Promise<void> {
  if (!preview.value || addressId.value === null) return
  submitting.value = true
  try {
    const order = await orderApi.create({
      address_id: addressId.value,
      cart_item_ids: cartItemIds.value,
      coupon_id: couponId.value,
      remark: remark.value.trim() || undefined,
    })
    // 后端下单时已把商品移出购物车，这里同步本地状态省一次请求
    cartStore.removeMany(cartItemIds.value)
    toast.success('订单提交成功')
    router.push(`/orders/${order.order_no}`)
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    await cartStore.load()
  } catch (e) {
    toast.error(errMsg(e))
    return
  }

  // 没有勾选任何商品就没法结算，直接送回购物车
  if (cartItemIds.value.length === 0) {
    toast.info('请先选择要结算的商品')
    router.replace('/cart')
    return
  }

  try {
    addresses.value = await userApi.listAddresses()
    const fallback = addresses.value.find((a) => a.is_default === 1) ?? addresses.value[0]
    addressId.value = fallback?.id ?? null
  } catch (e) {
    toast.error(errMsg(e))
  }

  if (addressId.value !== null) await loadPreview()
})
</script>

<template>
  <div class="mx-auto max-w-[1100px] px-6 py-10 md:py-14">
    <header class="border-b border-rule pb-6">
      <p class="eyebrow">确认订单</p>
      <h1 class="section-title mt-2">核对信息后提交</h1>
    </header>

    <div class="mt-8 grid lg:grid-cols-12 gap-10">
      <!-- ================= 左：信息填写 ================= -->
      <div class="lg:col-span-7 space-y-10">
        <!-- 收货地址 -->
        <section>
          <div class="flex items-center justify-between mb-4">
            <h2 class="eyebrow">收货地址</h2>
            <RouterLink
              to="/profile/addresses"
              class="text-xs text-ink-3 hover:text-accent transition-colors"
            >
              管理地址 →
            </RouterLink>
          </div>

          <div v-if="!addresses.length" class="card-flat p-5 text-sm text-ink-2">
            你还没有添加收货地址，
            <RouterLink to="/profile/addresses" class="text-accent hover:underline">
              去添加一个
            </RouterLink>
            才能下单。
          </div>

          <template v-else>
            <button
              class="w-full text-left card p-5 hover:border-rule-strong transition-colors"
              @click="addressOpen = !addressOpen"
            >
              <div v-if="currentAddress" class="flex items-start justify-between gap-4">
                <div>
                  <p class="text-[15px] text-ink">
                    {{ currentAddress.receiver_name }}
                    <span class="ml-3 text-[13px] text-ink-3 tnum">
                      {{ currentAddress.receiver_phone }}
                    </span>
                    <span v-if="currentAddress.is_default === 1" class="ml-3 tag tag-accent-soft">
                      默认
                    </span>
                  </p>
                  <p class="mt-2 text-[13px] text-ink-2 leading-relaxed">
                    {{ currentAddress.province }}{{ currentAddress.city
                    }}{{ currentAddress.district }}{{ currentAddress.detail }}
                  </p>
                </div>
                <span class="text-xs text-ink-3 shrink-0">
                  {{ addressOpen ? '收起' : '更换' }}
                </span>
              </div>
              <span v-else class="text-sm text-ink-2">请选择收货地址</span>
            </button>

            <ul v-if="addressOpen" class="mt-2 border border-rule divide-y divide-rule">
              <li v-for="a in addresses" :key="a.id">
                <button
                  class="w-full text-left px-5 py-4 transition-colors"
                  :class="a.id === addressId ? 'bg-accent-soft' : 'hover:bg-paper-2'"
                  @click="selectAddress(a)"
                >
                  <p class="text-[14px] text-ink">
                    {{ a.receiver_name }}
                    <span class="ml-3 text-[12px] text-ink-3 tnum">{{ a.receiver_phone }}</span>
                    <span v-if="a.is_default === 1" class="ml-3 tag tag-muted">默认</span>
                  </p>
                  <p class="mt-1 text-[12.5px] text-ink-2">
                    {{ a.province }}{{ a.city }}{{ a.district }}{{ a.detail }}
                  </p>
                </button>
              </li>
            </ul>
          </template>
        </section>

        <!-- 优惠券 -->
        <section>
          <h2 class="eyebrow mb-4">优惠券</h2>

          <div v-if="previewLoading && !preview" class="py-3">
            <LoadingBlock variant="text" :count="1" />
          </div>

          <div v-else-if="!preview?.available_coupons.length" class="text-sm text-ink-3 py-3">
            本单暂无可用优惠券。
          </div>

          <template v-else>
            <button
              class="w-full text-left card p-5 flex items-center justify-between gap-4 hover:border-rule-strong transition-colors"
              @click="couponOpen = !couponOpen"
            >
              <span v-if="chosenCoupon" class="flex items-baseline gap-3">
                <span class="font-display text-xl text-accent">
                  {{ couponValueText(chosenCoupon.coupon) }}
                </span>
                <span class="text-[13px] text-ink-2">{{ chosenCoupon.coupon.name }}</span>
              </span>
              <span v-else class="text-sm text-ink-2">不使用优惠券</span>
              <span class="text-xs text-ink-3 shrink-0">
                {{ couponOpen ? '收起' : `可选 ${preview.available_coupons.length} 张` }}
              </span>
            </button>

            <ul v-if="couponOpen" class="mt-2 border border-rule divide-y divide-rule">
              <!-- 显式"不使用"：传 coupon_id=null，后端不做抵扣 -->
              <li>
                <button
                  class="w-full text-left px-5 py-4 flex items-center justify-between gap-4 transition-colors"
                  :class="couponChosen && couponId === null ? 'bg-accent-soft' : 'hover:bg-paper-2'"
                  @click="selectCoupon(null)"
                >
                  <span class="text-sm text-ink-2">不使用优惠券</span>
                </button>
              </li>
              <li v-for="uc in preview.available_coupons" :key="uc.id">
                <button
                  class="w-full text-left px-5 py-4 flex items-center justify-between gap-4 transition-colors"
                  :class="uc.id === couponId ? 'bg-accent-soft' : 'hover:bg-paper-2'"
                  @click="selectCoupon(uc.id)"
                >
                  <span>
                    <span class="font-display text-lg text-accent">
                      {{ couponValueText(uc.coupon) }}
                    </span>
                    <span class="ml-3 text-[13px] text-ink-2">{{ uc.coupon.name }}</span>
                    <span class="block mt-1 text-[11.5px] text-ink-3">
                      {{ couponConditionText(uc.coupon) }} · 有效期至
                      {{ formatDate(uc.expired_at) }}
                    </span>
                  </span>
                  <span v-if="uc.id === preview.best_coupon_id" class="tag tag-accent shrink-0">
                    最优
                  </span>
                </button>
              </li>
            </ul>
          </template>
        </section>

        <!-- 商品清单 -->
        <section>
          <h2 class="eyebrow mb-4">商品清单</h2>

          <div v-if="previewLoading && !preview">
            <LoadingBlock variant="row" :count="2" />
          </div>

          <ul v-else-if="preview" class="border-t border-rule">
            <li
              v-for="it in preview.items"
              :key="it.id"
              class="flex items-center gap-4 py-4 border-b border-rule"
            >
              <div class="w-14 shrink-0 border border-rule">
                <AppImage :src="it.product_image" :alt="it.product_name" :seed="it.product_name" />
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-[13.5px] text-ink line-clamp-1">{{ it.product_name }}</p>
                <p class="mt-1 text-[11.5px] text-ink-3 tnum">
                  {{ it.price }} × {{ it.quantity }}
                </p>
              </div>
              <MoneyText :value="it.subtotal" size="sm" />
            </li>
          </ul>
        </section>

        <!-- 备注 -->
        <section>
          <label for="remark" class="eyebrow mb-3 block">订单备注</label>
          <textarea
            id="remark"
            v-model="remark"
            rows="3"
            maxlength="200"
            placeholder="有特殊要求可以写在这里（选填）"
            class="field-boxed w-full text-[14px] resize-none"
          />
          <p class="mt-1 text-right text-[11px] text-ink-4 tnum">{{ remark.length }}/200</p>
        </section>
      </div>

      <!-- ================= 右：金额汇总 ================= -->
      <aside class="lg:col-span-5">
        <div class="lg:sticky lg:top-28 card">
          <h2 class="px-6 py-4 border-b border-rule eyebrow">金额明细</h2>

          <div v-if="previewLoading && !preview" class="p-6">
            <LoadingBlock variant="text" :count="4" />
          </div>

          <div v-else-if="!preview" class="p-6">
            <p class="text-sm text-accent">{{ previewError || '金额试算失败' }}</p>
            <button class="btn btn-outline btn-sm mt-4" @click="loadPreview">重试</button>
          </div>

          <template v-else>
            <dl class="px-6 py-5 space-y-3 text-[13.5px]">
              <div class="flex justify-between">
                <dt class="text-ink-3">商品总额</dt>
                <dd><MoneyText :value="preview.total_amount" size="sm" /></dd>
              </div>
              <div class="flex justify-between">
                <dt class="text-ink-3">优惠</dt>
                <dd>
                  <span v-if="Number(preview.discount_amount) > 0" class="text-accent tnum">
                    −¥{{ preview.discount_amount }}
                  </span>
                  <span v-else class="text-ink-3">—</span>
                </dd>
              </div>
              <div class="flex justify-between">
                <dt class="text-ink-3">运费</dt>
                <dd><MoneyText :value="preview.freight_amount" size="sm" /></dd>
              </div>
            </dl>

            <div class="px-6 py-5 border-t border-rule flex items-baseline justify-between">
              <span class="text-sm text-ink-2">实付</span>
              <MoneyText :value="preview.pay_amount" size="lg" accent />
            </div>

            <div class="px-6 pb-6">
              <button
                class="btn btn-accent btn-lg btn-block"
                :disabled="submitting || addressId === null"
                @click="submit"
              >
                {{ submitting ? '提交中…' : addressId === null ? '请先选择地址' : '提交订单' }}
              </button>
              <p class="mt-3 text-center text-[11px] text-ink-3">
                共 {{ cartItemIds.length }} 种商品 · 提交后请在 30 分钟内完成支付
              </p>
            </div>
          </template>
        </div>
      </aside>
    </div>
  </div>
</template>
