<script setup lang="ts">
/**
 * 收货地址管理。
 *
 * 新增和编辑共用同一个表单弹层：两种场景字段完全一致，
 * 拆成两套只会让校验逻辑写两遍、改一处漏一处。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ApiError, userApi } from '@/api'
import type { Address, AddressPayload } from '@/types'
import { toast } from '@/utils/toast'
import EmptyState from '@/components/EmptyState.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import { maskPhone } from '@/utils/format'

type FieldKey =
  | 'receiver_name'
  | 'receiver_phone'
  | 'province'
  | 'city'
  | 'district'
  | 'detail'

const list = ref<Address[]>([])
const loading = ref(true)

/** 弹层：editing 为 null 表示新增 */
const formOpen = ref(false)
const editing = ref<Address | null>(null)
const saving = ref(false)

const form = reactive({
  receiver_name: '',
  receiver_phone: '',
  province: '',
  city: '',
  district: '',
  detail: '',
  postal_code: '',
  is_default: false,
})

const errors = reactive<Record<FieldKey, string>>({
  receiver_name: '',
  receiver_phone: '',
  province: '',
  city: '',
  district: '',
  detail: '',
})

const PHONE_RE = /^1\d{10}$/

const dialogTitle = computed(() => (editing.value ? '编辑收货地址' : '新增收货地址'))

async function load() {
  loading.value = true
  try {
    list.value = await userApi.listAddresses()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载地址失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)

function resetErrors() {
  ;(Object.keys(errors) as FieldKey[]).forEach((k) => (errors[k] = ''))
}

function check(field: FieldKey) {
  switch (field) {
    case 'receiver_name':
      errors.receiver_name = form.receiver_name.trim() ? '' : '请输入收货人姓名'
      break
    case 'receiver_phone':
      if (!form.receiver_phone) errors.receiver_phone = '请输入手机号'
      else if (!PHONE_RE.test(form.receiver_phone)) errors.receiver_phone = '请输入 11 位有效手机号'
      else errors.receiver_phone = ''
      break
    case 'province':
      errors.province = form.province.trim() ? '' : '请输入省份'
      break
    case 'city':
      errors.city = form.city.trim() ? '' : '请输入城市'
      break
    case 'district':
      errors.district = form.district.trim() ? '' : '请输入区县'
      break
    case 'detail':
      errors.detail = form.detail.trim() ? '' : '请输入详细地址'
      break
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    receiver_name: '',
    receiver_phone: '',
    province: '',
    city: '',
    district: '',
    detail: '',
    postal_code: '',
    is_default: list.value.length === 0, // 第一个地址默认设为默认，省一次点击
  })
  resetErrors()
  formOpen.value = true
}

function openEdit(a: Address) {
  editing.value = a
  Object.assign(form, {
    receiver_name: a.receiver_name,
    // 编辑时显示完整手机号，脱敏只用于列表展示
    receiver_phone: a.receiver_phone,
    province: a.province,
    city: a.city,
    district: a.district,
    detail: a.detail,
    postal_code: a.postal_code ?? '',
    is_default: a.is_default === 1,
  })
  resetErrors()
  formOpen.value = true
}

function closeForm() {
  if (saving.value) return
  formOpen.value = false
}

async function submit() {
  ;(Object.keys(errors) as FieldKey[]).forEach(check)
  if (Object.values(errors).some(Boolean)) return

  const payload: AddressPayload = {
    receiver_name: form.receiver_name.trim(),
    receiver_phone: form.receiver_phone.trim(),
    province: form.province.trim(),
    city: form.city.trim(),
    district: form.district.trim(),
    detail: form.detail.trim(),
    postal_code: form.postal_code.trim() || null,
    is_default: form.is_default ? 1 : 0,
  }

  saving.value = true
  try {
    if (editing.value) {
      await userApi.updateAddress(editing.value.id, payload)
      toast.success('地址已更新')
    } else {
      await userApi.createAddress(payload)
      toast.success('地址已添加')
    }
    formOpen.value = false
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '保存地址失败')
  } finally {
    saving.value = false
  }
}

async function setDefault(a: Address) {
  if (a.is_default === 1) return
  try {
    await userApi.setDefaultAddress(a.id)
    toast.success('已设为默认地址')
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '设置失败')
  }
}

/* ---------- 删除 ---------- */
const deleteTarget = ref<Address | null>(null)
const deleting = ref(false)

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return

  deleting.value = true
  try {
    await userApi.deleteAddress(target.id)
    toast.success('地址已删除')
    deleteTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '删除失败')
  } finally {
    deleting.value = false
  }
}

/** 完整地址：省市区不加分隔符，符合中文地址书写习惯 */
function fullAddress(a: Address): string {
  return `${a.province}${a.city}${a.district}${a.detail}`
}
</script>

<template>
  <div class="mx-auto max-w-[880px] px-6 py-10 md:py-14">
    <div class="flex items-end justify-between gap-4">
      <div>
        <p class="eyebrow">Addresses</p>
        <h1 class="section-title mt-2">收货地址</h1>
      </div>
      <button class="btn btn-accent" @click="openCreate">新增地址</button>
    </div>

    <div class="mt-8">
      <LoadingBlock v-if="loading" variant="row" :count="3" />

      <EmptyState
        v-else-if="list.length === 0"
        glyph="◎"
        title="还没有收货地址"
        description="添加一个地址，下单时就不用每次重新填写了。"
        action-text="新增地址"
        @action="openCreate"
      />

      <div v-else class="space-y-4">
        <article
          v-for="a in list"
          :key="a.id"
          class="card p-5 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between"
        >
          <div class="min-w-0">
            <div class="flex items-center gap-3 flex-wrap">
              <span class="font-medium">{{ a.receiver_name }}</span>
              <span class="text-sm text-ink-2 tnum">{{ maskPhone(a.receiver_phone) }}</span>
              <span v-if="a.is_default === 1" class="tag tag-accent-soft">默认</span>
            </div>
            <p class="mt-2 text-sm text-ink-2 leading-relaxed">{{ fullAddress(a) }}</p>
            <p v-if="a.postal_code" class="mt-1 text-xs text-ink-3 tnum">
              邮编 {{ a.postal_code }}
            </p>
          </div>

          <div class="flex items-center gap-2 shrink-0">
            <button
              v-if="a.is_default !== 1"
              class="btn btn-ghost btn-sm"
              @click="setDefault(a)"
            >
              设为默认
            </button>
            <button class="btn btn-ghost btn-sm" @click="openEdit(a)">编辑</button>
            <button class="btn btn-ghost btn-sm text-accent" @click="deleteTarget = a">删除</button>
          </div>
        </article>
      </div>
    </div>

    <!-- 新增 / 编辑弹层 -->
    <Teleport to="body">
      <Transition name="fade">
        <div
          v-if="formOpen"
          class="fixed inset-0 z-[110] flex items-start justify-center p-4 overflow-y-auto bg-ink/32 backdrop-blur-[2px]"
          @click.self="closeForm"
        >
          <div
            class="w-full max-w-[560px] my-8 bg-paper border border-rule"
            role="dialog"
            aria-modal="true"
          >
            <div class="px-6 py-4 border-b border-rule flex items-center justify-between">
              <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">
                {{ dialogTitle }}
              </h2>
              <button
                class="text-ink-3 hover:text-ink transition-colors text-xl leading-none"
                aria-label="关闭"
                @click="closeForm"
              >
                ×
              </button>
            </div>

            <form class="px-6 py-6 space-y-5" novalidate @submit.prevent="submit">
              <div class="grid gap-5 sm:grid-cols-2">
                <div>
                  <label class="field-label" for="ad-name">收货人</label>
                  <input
                    id="ad-name"
                    v-model="form.receiver_name"
                    class="field"
                    type="text"
                    placeholder="请输入姓名"
                    @blur="check('receiver_name')"
                    @input="errors.receiver_name = ''"
                  />
                  <p v-if="errors.receiver_name" class="field-error">{{ errors.receiver_name }}</p>
                </div>

                <div>
                  <label class="field-label" for="ad-phone">手机号</label>
                  <input
                    id="ad-phone"
                    v-model="form.receiver_phone"
                    class="field tnum"
                    type="tel"
                    maxlength="11"
                    placeholder="11 位手机号"
                    @blur="check('receiver_phone')"
                    @input="errors.receiver_phone = ''"
                  />
                  <p v-if="errors.receiver_phone" class="field-error">
                    {{ errors.receiver_phone }}
                  </p>
                </div>
              </div>

              <div class="grid gap-4 sm:grid-cols-3">
                <div>
                  <label class="field-label" for="ad-province">省</label>
                  <input
                    id="ad-province"
                    v-model="form.province"
                    class="field-boxed w-full"
                    type="text"
                    placeholder="浙江省"
                    @blur="check('province')"
                    @input="errors.province = ''"
                  />
                  <p v-if="errors.province" class="field-error">{{ errors.province }}</p>
                </div>
                <div>
                  <label class="field-label" for="ad-city">市</label>
                  <input
                    id="ad-city"
                    v-model="form.city"
                    class="field-boxed w-full"
                    type="text"
                    placeholder="杭州市"
                    @blur="check('city')"
                    @input="errors.city = ''"
                  />
                  <p v-if="errors.city" class="field-error">{{ errors.city }}</p>
                </div>
                <div>
                  <label class="field-label" for="ad-district">区 / 县</label>
                  <input
                    id="ad-district"
                    v-model="form.district"
                    class="field-boxed w-full"
                    type="text"
                    placeholder="西湖区"
                    @blur="check('district')"
                    @input="errors.district = ''"
                  />
                  <p v-if="errors.district" class="field-error">{{ errors.district }}</p>
                </div>
              </div>

              <div>
                <label class="field-label" for="ad-detail">详细地址</label>
                <input
                  id="ad-detail"
                  v-model="form.detail"
                  class="field"
                  type="text"
                  placeholder="街道、门牌号、楼栋房间号"
                  @blur="check('detail')"
                  @input="errors.detail = ''"
                />
                <p v-if="errors.detail" class="field-error">{{ errors.detail }}</p>
              </div>

              <div>
                <label class="field-label" for="ad-postal">邮编（可选）</label>
                <input
                  id="ad-postal"
                  v-model="form.postal_code"
                  class="field tnum"
                  type="text"
                  maxlength="6"
                  placeholder="6 位邮编"
                />
              </div>

              <label class="flex items-center gap-2.5 text-sm cursor-pointer select-none">
                <input v-model="form.is_default" type="checkbox" class="accent-accent" />
                设为默认收货地址
              </label>

              <div class="pt-2 flex justify-end gap-2">
                <button type="button" class="btn btn-ghost" :disabled="saving" @click="closeForm">
                  取消
                </button>
                <button type="submit" class="btn btn-accent" :disabled="saving">
                  {{ saving ? '保存中…' : '保存' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </Transition>
    </Teleport>

    <ConfirmDialog
      :open="deleteTarget !== null"
      title="删除收货地址"
      :description="
        deleteTarget
          ? `确定删除「${deleteTarget.receiver_name} ${fullAddress(deleteTarget)}」吗？该操作不可撤销。`
          : ''
      "
      confirm-text="删除"
      danger
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />
  </div>
</template>
