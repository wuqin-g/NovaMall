<script setup lang="ts">
/**
 * 优惠券管理。
 *
 * 两类券的字段完全不同（满减要门槛+金额，折扣要折扣率+封顶），
 * 所以表单按类型动态显示字段，而不是把两套字段都摆出来让人猜哪几个该填。
 *
 * 折扣率在界面上用「折」：运营嘴里说的是"8.5 折"，
 * 让他们填 0.85 是反直觉的。提交时才转成 0.85。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ApiError, adminApi } from '@/api'
import type { Coupon, CouponPayload, CouponType } from '@/types'
import LoadingBlock from '@/components/LoadingBlock.vue'
import EmptyState from '@/components/EmptyState.vue'
import {
  couponConditionText,
  couponValueText,
  formatDateTime,
} from '@/utils/format'
import { toast } from '@/utils/toast'

/* ------------------------------------------------------------
   列表
   ------------------------------------------------------------ */

const list = ref<Coupon[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    list.value = await adminApi.listCoupons()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载优惠券失败')
  } finally {
    loading.value = false
  }
}

/** 已过期判断用当前时间对比 end_at —— 后端也会返回 is_active，但过期更直观 */
function isExpired(c: Coupon): boolean {
  return new Date(c.end_at).getTime() < Date.now()
}

/** 领取进度。发行量为 0 时兜底，避免除零 */
function progress(c: Coupon): number {
  if (c.total_count <= 0) return 0
  return Math.min(100, Math.round((c.received_count / c.total_count) * 100))
}

const TYPE_LABEL: Record<CouponType, string> = {
  full_reduction: '满减',
  discount: '折扣',
}

/* ------------------------------------------------------------
   新增模态
   ------------------------------------------------------------ */

interface CouponForm {
  name: string
  type: CouponType
  threshold: string
  amount: string
  /** 界面单位是「折」（8.5），提交时 /10 转成 0.85 */
  discountRate: string
  maxDiscount: string
  totalCount: string
  perUserLimit: string
  /** datetime-local 值，形如 2026-09-14T10:30 */
  startAt: string
  endAt: string
}

const pad = (n: number) => String(n).padStart(2, '0')

/** 生成 datetime-local 需要的本地时间字符串（不能直接 toISOString，那是 UTC） */
function localInput(offsetDays = 0): string {
  const d = new Date(Date.now() + offsetDays * 86400_000)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const emptyForm = (): CouponForm => ({
  name: '',
  type: 'full_reduction',
  threshold: '',
  amount: '',
  discountRate: '',
  maxDiscount: '',
  totalCount: '1000',
  perUserLimit: '1',
  startAt: localInput(0),
  endAt: localInput(30),
})

const modalOpen = ref(false)
const form = reactive<CouponForm>(emptyForm())
const errors = ref<Record<string, string>>({})
const submitting = ref(false)

function openCreate() {
  Object.assign(form, emptyForm())
  errors.value = {}
  modalOpen.value = true
}

function closeModal() {
  if (submitting.value) return
  modalOpen.value = false
}

const isFullReduction = computed(() => form.type === 'full_reduction')

function validate(): boolean {
  const e: Record<string, string> = {}

  if (!form.name.trim()) e.name = '券名称必填'

  const total = Number(form.totalCount)
  if (!form.totalCount.trim() || !Number.isInteger(total) || total <= 0) {
    e.totalCount = '发行量必须是正整数'
  }

  const per = Number(form.perUserLimit)
  if (!form.perUserLimit.trim() || !Number.isInteger(per) || per <= 0) {
    e.perUserLimit = '每人限领必须是正整数'
  }

  if (!form.startAt) e.startAt = '请选择开始时间'
  if (!form.endAt) e.endAt = '请选择结束时间'
  if (form.startAt && form.endAt && new Date(form.endAt) <= new Date(form.startAt)) {
    e.endAt = '结束时间必须晚于开始时间'
  }

  if (isFullReduction.value) {
    const threshold = Number(form.threshold)
    if (!form.threshold.trim() || Number.isNaN(threshold) || threshold < 0) {
      e.threshold = '满减券必须填写门槛金额'
    }
    const amount = Number(form.amount)
    if (!form.amount.trim() || Number.isNaN(amount) || amount <= 0) {
      e.amount = '满减券必须填写减免金额'
    }
  } else {
    const rate = Number(form.discountRate)
    // 界面上 0 < 折数 ≤ 10；10 折等于不打折，没意义，所以上限取 9.9
    if (!form.discountRate.trim() || Number.isNaN(rate) || rate <= 0 || rate >= 10) {
      e.discountRate = '折扣率必须在 0 - 10 折之间（例如 8.5）'
    }
    if (form.maxDiscount.trim()) {
      const max = Number(form.maxDiscount)
      if (Number.isNaN(max) || max < 0) e.maxDiscount = '最高抵扣必须是非负数字'
    }
  }

  errors.value = e
  return Object.keys(e).length === 0
}

function toMoney(raw: string): string {
  return Number(raw).toFixed(2)
}

async function submit() {
  if (!validate()) return
  submitting.value = true
  try {
    const payload: CouponPayload = {
      name: form.name.trim(),
      type: form.type,
      threshold: form.threshold.trim() ? toMoney(form.threshold) : '0.00',
      amount: isFullReduction.value ? toMoney(form.amount) : null,
      discount: isFullReduction.value ? null : String(Number(form.discountRate) / 10),
      max_discount: !isFullReduction.value && form.maxDiscount.trim()
        ? toMoney(form.maxDiscount)
        : null,
      total_count: Number(form.totalCount),
      per_user_limit: Number(form.perUserLimit),
      // datetime-local 是本地时间，接口要 UTC ISO
      start_at: new Date(form.startAt).toISOString(),
      end_at: new Date(form.endAt).toISOString(),
    }

    await adminApi.createCoupon(payload)
    toast.success('优惠券已创建')
    modalOpen.value = false
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '创建失败')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-5">
    <!-- ---------- 工具栏 ---------- -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <p class="text-xs text-ink-3">
        券一旦发行不可修改面额与有效期，如需调整请新建一张并停用旧的。
      </p>
      <button class="btn btn-primary" @click="openCreate">新增优惠券</button>
    </div>

    <!-- ---------- 表格 ---------- -->
    <div class="card overflow-x-auto">
      <LoadingBlock v-if="loading" variant="row" :count="5" />

      <EmptyState
        v-else-if="!list.length"
        title="还没有优惠券"
        description="创建一张满减券或折扣券来拉动转化。"
        action-text="新增优惠券"
        @action="openCreate"
      />

      <table v-else class="table min-w-[1080px]">
        <thead>
          <tr>
            <th>名称</th>
            <th class="w-16">类型</th>
            <th class="w-24">面额</th>
            <th class="w-44">门槛</th>
            <th class="w-20">发行量</th>
            <th class="w-40">已领取</th>
            <th class="w-20">每人限领</th>
            <th class="w-40">有效期</th>
            <th class="w-20">状态</th>
          </tr>
        </thead>

        <tbody>
          <tr
            v-for="c in list"
            :key="c.id"
            :class="isExpired(c) ? 'opacity-45' : ''"
          >
            <td>
              <p class="text-sm">{{ c.name }}</p>
              <span v-if="isExpired(c)" class="tag tag-muted mt-1">已过期</span>
            </td>

            <td>
              <span class="tag" :class="c.type === 'full_reduction' ? 'tag-info' : 'tag-accent-soft'">
                {{ TYPE_LABEL[c.type] }}
              </span>
            </td>

            <td class="font-medium">{{ couponValueText(c) }}</td>

            <td class="text-xs text-ink-2">{{ couponConditionText(c) }}</td>

            <td class="tnum text-ink-2">{{ c.total_count }}</td>

            <!-- 领取进度：快满（>90%）时转 accent，提示该补券了 -->
            <td>
              <div class="flex items-center gap-2">
                <div class="flex-1 h-1.5 bg-paper-3 min-w-[60px]">
                  <div
                    class="h-full"
                    :class="progress(c) > 90 ? 'bg-accent' : 'bg-ink'"
                    :style="{ width: `${progress(c)}%` }"
                  />
                </div>
                <span class="tnum text-xs text-ink-3 shrink-0">
                  {{ c.received_count }}/{{ c.total_count }}
                </span>
              </div>
            </td>

            <td class="tnum text-ink-2">{{ c.per_user_limit }}</td>

            <td class="tnum text-xs text-ink-3">
              <p>{{ formatDateTime(c.start_at) }}</p>
              <p class="mt-0.5">→ {{ formatDateTime(c.end_at) }}</p>
            </td>

            <td>
              <span class="tag" :class="isExpired(c) ? 'tag-muted' : c.is_active === 1 ? 'tag-success' : 'tag-muted'">
                {{ isExpired(c) ? '已结束' : c.is_active === 1 ? '进行中' : '已停用' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ---------- 新增模态 ---------- -->
    <Teleport to="body">
      <Transition name="fade">
        <div
          v-if="modalOpen"
          class="fixed inset-0 z-[120] flex items-start justify-center p-4 bg-ink/32 backdrop-blur-[2px] overflow-y-auto"
          @click.self="closeModal"
        >
          <div class="w-full max-w-[620px] my-6 bg-paper border border-rule">
            <div class="px-6 py-4 border-b border-rule">
              <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">新增优惠券</h2>
            </div>

            <div class="px-6 py-5 space-y-4">
              <div>
                <label class="field-label">券名称 *</label>
                <input v-model="form.name" class="field field-boxed" type="text" placeholder="例如：满 100 减 20" />
                <p v-if="errors.name" class="field-error">{{ errors.name }}</p>
              </div>

              <div>
                <label class="field-label">类型 *</label>
                <select v-model="form.type" class="field field-boxed">
                  <option value="full_reduction">满减</option>
                  <option value="discount">折扣</option>
                </select>
              </div>

              <!-- 满减：门槛 + 减免金额 -->
              <div v-if="isFullReduction" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="field-label">满多少（元）*</label>
                  <input v-model="form.threshold" class="field field-boxed" type="number" min="0" step="0.01" placeholder="100.00" />
                  <p v-if="errors.threshold" class="field-error">{{ errors.threshold }}</p>
                </div>
                <div>
                  <label class="field-label">减多少（元）*</label>
                  <input v-model="form.amount" class="field field-boxed" type="number" min="0" step="0.01" placeholder="20.00" />
                  <p v-if="errors.amount" class="field-error">{{ errors.amount }}</p>
                </div>
              </div>

              <!-- 折扣：折扣率 + 封顶 -->
              <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="field-label">折扣率（折）*</label>
                  <input v-model="form.discountRate" class="field field-boxed" type="number" min="0" max="9.9" step="0.1" placeholder="8.5" />
                  <p class="mt-1 text-xs text-ink-3">填 8.5 表示 8.5 折，系统会转成 0.85</p>
                  <p v-if="errors.discountRate" class="field-error">{{ errors.discountRate }}</p>
                </div>
                <div>
                  <label class="field-label">最高抵扣（元）</label>
                  <input v-model="form.maxDiscount" class="field field-boxed" type="number" min="0" step="0.01" placeholder="选填，如 200.00" />
                  <p v-if="errors.maxDiscount" class="field-error">{{ errors.maxDiscount }}</p>
                </div>
              </div>

              <!-- 折扣券也有门槛（0 表示无门槛） -->
              <div v-if="!isFullReduction">
                <label class="field-label">使用门槛（元）</label>
                <input v-model="form.threshold" class="field field-boxed" type="number" min="0" step="0.01" placeholder="留空或 0 表示无门槛" />
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="field-label">发行总量 *</label>
                  <input v-model="form.totalCount" class="field field-boxed" type="number" min="1" step="1" placeholder="1000" />
                  <p v-if="errors.totalCount" class="field-error">{{ errors.totalCount }}</p>
                </div>
                <div>
                  <label class="field-label">每人限领 *</label>
                  <input v-model="form.perUserLimit" class="field field-boxed" type="number" min="1" step="1" placeholder="1" />
                  <p v-if="errors.perUserLimit" class="field-error">{{ errors.perUserLimit }}</p>
                </div>

                <div>
                  <label class="field-label">开始时间 *</label>
                  <input v-model="form.startAt" class="field field-boxed tnum" type="datetime-local" />
                  <p v-if="errors.startAt" class="field-error">{{ errors.startAt }}</p>
                </div>
                <div>
                  <label class="field-label">结束时间 *</label>
                  <input v-model="form.endAt" class="field field-boxed tnum" type="datetime-local" />
                  <p v-if="errors.endAt" class="field-error">{{ errors.endAt }}</p>
                </div>
              </div>
            </div>

            <div class="px-6 py-4 bg-paper-2 border-t border-rule flex justify-end gap-2">
              <button class="btn btn-ghost btn-sm" :disabled="submitting" @click="closeModal">取消</button>
              <button class="btn btn-primary btn-sm" :disabled="submitting" @click="submit">
                {{ submitting ? '创建中…' : '创建优惠券' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
