<script setup lang="ts">
/**
 * 优惠券中心 / 我的优惠券。
 *
 * 券卡片刻意做成「左面额 + 右条件」的票券结构，和商品卡片区分开：
 * 左边色块承载面额（唯一需要被一眼看到的信息），右边是条件、期限和操作。
 */
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, couponApi } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import {
  COUPON_STATUS,
  couponConditionText,
  couponValueText,
  formatDate,
} from '@/utils/format'
import type { Coupon, UserCoupon, UserCouponStatus } from '@/types'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

type Tab = 'center' | 'mine'
const tab = ref<Tab>(route.query.tab === 'mine' ? 'mine' : 'center')

const center = ref<Coupon[]>([])
const centerLoading = ref(true)
const receivingId = ref<number | null>(null)

const mine = ref<UserCoupon[]>([])
const mineLoading = ref(false)
const mineStatus = ref<UserCouponStatus | ''>('')

const MINE_FILTERS: Array<{ value: UserCouponStatus | ''; label: string }> = [
  { value: '', label: '全部' },
  { value: 'unused', label: '未使用' },
  { value: 'used', label: '已使用' },
  { value: 'expired', label: '已过期' },
]

function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败'
}

async function loadCenter(): Promise<void> {
  centerLoading.value = true
  try {
    center.value = await couponApi.list()
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    centerLoading.value = false
  }
}

async function loadMine(): Promise<void> {
  if (!userStore.isLoggedIn) {
    mine.value = []
    return
  }
  mineLoading.value = true
  try {
    mine.value = await couponApi.mine(mineStatus.value || undefined)
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    mineLoading.value = false
  }
}

async function receive(c: Coupon): Promise<void> {
  if (c.received) return
  if (!userStore.isLoggedIn) {
    toast.info('请先登录')
    router.push({ name: 'login', query: { redirect: '/coupons' } })
    return
  }

  receivingId.value = c.id
  try {
    await couponApi.receive(c.id)
    toast.success('领取成功，可在「我的优惠券」查看')
    await loadCenter()
  } catch (e) {
    toast.error(errMsg(e))
  } finally {
    receivingId.value = null
  }
}

function soldOut(c: Coupon): boolean {
  return c.received_count >= c.total_count
}

onMounted(() => {
  loadCenter()
  if (tab.value === 'mine') loadMine()
})

watch(tab, (t) => {
  router.replace({ query: t === 'mine' ? { tab: 'mine' } : {} })
  if (t === 'mine') loadMine()
})

watch(mineStatus, () => {
  if (tab.value === 'mine') loadMine()
})
</script>

<template>
  <div class="mx-auto max-w-[1100px] px-6 py-10 md:py-14">
    <header class="border-b border-rule pb-6">
      <p class="eyebrow">优惠券</p>
      <h1 class="section-title mt-2">先领券，再下单</h1>
    </header>

    <!-- Tab -->
    <div class="mt-6 flex items-center gap-1 border-b border-rule">
      <button
        class="px-4 py-2.5 text-sm transition-colors border-b-2 -mb-px"
        :class="tab === 'center' ? 'border-accent text-accent' : 'border-transparent text-ink-2 hover:text-ink'"
        @click="tab = 'center'"
      >
        领券中心
      </button>
      <button
        class="px-4 py-2.5 text-sm transition-colors border-b-2 -mb-px"
        :class="tab === 'mine' ? 'border-accent text-accent' : 'border-transparent text-ink-2 hover:text-ink'"
        @click="tab = 'mine'"
      >
        我的优惠券
      </button>
    </div>

    <!-- ================= 领券中心 ================= -->
    <template v-if="tab === 'center'">
      <div v-if="centerLoading" class="mt-10">
        <LoadingBlock variant="row" :count="4" />
      </div>

      <EmptyState
        v-else-if="!center.length"
        glyph="·"
        title="暂时没有可领取的优惠券"
        description="新的活动券会在这里出现，过段时间再来看看。"
      />

      <ul v-else class="mt-8 space-y-4">
        <li v-for="c in center" :key="c.id" class="card flex overflow-hidden reveal">
          <!-- 面额 -->
          <div
            class="w-28 sm:w-36 shrink-0 bg-accent-soft border-r border-dashed border-rule-strong flex flex-col items-center justify-center py-6 px-2"
          >
            <span class="font-display text-2xl sm:text-3xl text-accent leading-none">
              {{ couponValueText(c) }}
            </span>
            <span class="mt-2 text-[11px] text-accent/70">
              {{ c.type === 'full_reduction' ? '满减券' : '折扣券' }}
            </span>
          </div>

          <!-- 内容 -->
          <div class="flex-1 min-w-0 p-5 flex flex-col sm:flex-row sm:items-center gap-4">
            <div class="flex-1 min-w-0">
              <h3 class="text-[15px] text-ink">{{ c.name }}</h3>
              <p class="mt-1.5 text-[12.5px] text-ink-3">{{ couponConditionText(c) }}</p>
              <p class="mt-1 text-[11.5px] text-ink-4 tnum">
                有效期 {{ formatDate(c.start_at) }} – {{ formatDate(c.end_at) }}
              </p>
              <p class="mt-1.5 text-[11px] text-ink-4 tnum">
                已领 {{ c.received_count }} / {{ c.total_count }} · 每人限领 {{ c.per_user_limit }} 张
              </p>
            </div>

            <div class="shrink-0">
              <button
                v-if="c.received"
                class="btn btn-outline btn-sm"
                disabled
              >
                已领取
              </button>
              <button
                v-else-if="soldOut(c)"
                class="btn btn-outline btn-sm"
                disabled
              >
                已领完
              </button>
              <button
                v-else
                class="btn btn-accent btn-sm"
                :disabled="receivingId !== null"
                @click="receive(c)"
              >
                {{ receivingId === c.id ? '领取中…' : '立即领取' }}
              </button>
            </div>
          </div>
        </li>
      </ul>
    </template>

    <!-- ================= 我的优惠券 ================= -->
    <template v-else>
      <div v-if="!userStore.isLoggedIn">
        <EmptyState
          glyph="·"
          title="登录后查看我的优惠券"
          description="领取和使用记录都绑定在账号上。"
          action-text="去登录"
          @action="router.push({ name: 'login', query: { redirect: '/coupons?tab=mine' } })"
        />
      </div>

      <template v-else>
        <!-- 状态筛选 -->
        <div class="mt-5 flex items-center gap-1 flex-wrap">
          <button
            v-for="f in MINE_FILTERS"
            :key="f.value"
            class="px-3 py-1.5 text-[13px] transition-colors"
            :class="
              mineStatus === f.value
                ? 'bg-ink text-paper'
                : 'text-ink-2 hover:text-ink hover:bg-paper-2'
            "
            @click="mineStatus = f.value"
          >
            {{ f.label }}
          </button>
        </div>

        <div v-if="mineLoading" class="mt-8">
          <LoadingBlock variant="row" :count="3" />
        </div>

        <EmptyState
          v-else-if="!mine.length"
          glyph="·"
          title="这里还没有优惠券"
          description="去领券中心看看有什么可以领的。"
          action-text="去领券中心"
          @action="tab = 'center'"
        />

        <ul v-else class="mt-8 space-y-4">
          <li
            v-for="uc in mine"
            :key="uc.id"
            class="card flex overflow-hidden"
            :class="uc.status !== 'unused' && 'opacity-55'"
          >
            <!-- 面额 -->
            <div
              class="w-28 sm:w-36 shrink-0 flex flex-col items-center justify-center py-6 px-2 border-r border-dashed border-rule-strong"
              :class="uc.status === 'unused' ? 'bg-accent-soft' : 'bg-paper-3'"
            >
              <span
                class="font-display text-2xl sm:text-3xl leading-none"
                :class="uc.status === 'unused' ? 'text-accent' : 'text-ink-3'"
              >
                {{ couponValueText(uc.coupon) }}
              </span>
              <span class="mt-2 text-[11px]" :class="uc.status === 'unused' ? 'text-accent/70' : 'text-ink-4'">
                {{ uc.coupon.type === 'full_reduction' ? '满减券' : '折扣券' }}
              </span>
            </div>

            <!-- 内容 -->
            <div class="flex-1 min-w-0 p-5 flex flex-col sm:flex-row sm:items-center gap-4">
              <div class="flex-1 min-w-0">
                <h3 class="text-[15px] text-ink">{{ uc.coupon.name }}</h3>
                <p class="mt-1.5 text-[12.5px] text-ink-3">{{ couponConditionText(uc.coupon) }}</p>
                <p class="mt-1 text-[11.5px] text-ink-4 tnum">
                  {{
                    uc.status === 'used' && uc.used_at
                      ? `使用于 ${formatDate(uc.used_at)}`
                      : `有效期至 ${formatDate(uc.expired_at)}`
                  }}
                </p>
              </div>
              <span class="tag shrink-0 self-start sm:self-center" :class="`tag-${COUPON_STATUS[uc.status].tone}`">
                {{ COUPON_STATUS[uc.status].label }}
              </span>
            </div>
          </li>
        </ul>
      </template>
    </template>
  </div>
</template>
