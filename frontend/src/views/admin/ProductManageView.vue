<script setup lang="ts">
/**
 * 商品管理。
 *
 * 后台表格的三条取舍：
 * 1. 库存 ≤ 10 用 accent 显示 —— 运营最需要一眼扫到的就是「快没货了」，
 *    其余数字保持墨色，否则满屏红字等于没有重点。
 * 2. 软删除商品不隐藏：历史订单要能追溯，所以标灰 + 打标签。
 * 3. 新增与编辑共用一个模态，字段完全一致，避免两套表单慢慢长歪。
 */
import { onMounted, reactive, ref } from 'vue'
import { ApiError, adminApi, fileApi, productApi } from '@/api'
import type { AdminProduct } from '@/api'
import type { ProductPayload } from '@/types'
import AppImage from '@/components/AppImage.vue'
import MoneyText from '@/components/MoneyText.vue'
import Pagination from '@/components/Pagination.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import EmptyState from '@/components/EmptyState.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { toast } from '@/utils/toast'

/* ------------------------------------------------------------
   列表
   ------------------------------------------------------------ */

type StatusFilter = '' | 0 | 1

const filters = reactive({
  keyword: '',
  categoryId: '' as number | '',
  status: '' as StatusFilter,
})

const page = ref(1)
const size = ref(10)
const list = ref<AdminProduct[]>([])
const total = ref(0)
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await adminApi.listProducts({
      page: page.value,
      size: size.value,
      keyword: filters.keyword.trim() || undefined,
      category_id: filters.categoryId === '' ? undefined : filters.categoryId,
      status: filters.status === '' ? undefined : filters.status,
    })
    list.value = res.items
    total.value = res.total
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载商品失败')
  } finally {
    loading.value = false
  }
}

/** 筛选条件变化一律回到第一页，否则会停在一个不存在的页码上看到空表 */
function applyFilters() {
  page.value = 1
  load()
}

function changePage(p: number) {
  page.value = p
  load()
}

/* ------------------------------------------------------------
   分类下拉选项
   ------------------------------------------------------------ */

interface CatOption {
  id: number
  label: string
}

const categoryOptions = ref<CatOption[]>([])

/** 分类接口返回的是两级树，下拉框要扁平化；子分类用缩进符标识层级 */
async function loadCategories() {
  try {
    const tree = await productApi.categories()
    categoryOptions.value = tree.flatMap((c) => [
      { id: c.id, label: c.name },
      ...c.children.map((s) => ({ id: s.id, label: `　└ ${s.name}` })),
    ])
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载分类失败')
  }
}

/* ------------------------------------------------------------
   新增 / 编辑模态
   ------------------------------------------------------------ */

type Mode = 'create' | 'edit'

interface ProductForm {
  category_id: number | ''
  name: string
  subtitle: string
  price: string | number
  original_price: string | number
  stock: string | number
  unit: string
  main_image: string
  description: string
  status: number
}

const emptyForm = (): ProductForm => ({
  category_id: '',
  name: '',
  subtitle: '',
  price: '',
  original_price: '',
  stock: '0',
  unit: '件',
  main_image: '',
  description: '',
  status: 1,
})

const modalOpen = ref(false)
const mode = ref<Mode>('create')
const editingId = ref<number | null>(null)
const form = reactive<ProductForm>(emptyForm())
const errors = ref<Record<string, string>>({})
const submitting = ref(false)
const formLoading = ref(false)

function openCreate() {
  mode.value = 'create'
  editingId.value = null
  Object.assign(form, emptyForm())
  errors.value = {}
  modalOpen.value = true
}

async function openEdit(row: AdminProduct) {
  mode.value = 'edit'
  editingId.value = row.id
  Object.assign(form, emptyForm(), {
    category_id: row.category_id,
    name: row.name,
    subtitle: row.subtitle ?? '',
    price: row.price,
    original_price: row.original_price ?? '',
    stock: String(row.stock),
    main_image: row.main_image ?? '',
    status: row.status,
  })
  errors.value = {}
  modalOpen.value = true

  // 列表接口不带 description / unit，编辑时必须再拉一次详情
  formLoading.value = true
  try {
    const detail = await adminApi.getProductDetail(row.id)
    form.unit = detail.unit
    form.description = detail.description ?? ''
    form.main_image = detail.main_image ?? form.main_image
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载商品详情失败')
  } finally {
    formLoading.value = false
  }
}

function closeModal() {
  if (submitting.value) return
  modalOpen.value = false
}

function toMoney(raw: string | number): string {
  return Number(raw).toFixed(2)
}

function validate(): boolean {
  const e: Record<string, string> = {}

  if (!form.name.trim()) e.name = '商品名必填'

  if (form.category_id === '') e.category_id = '请选择分类'

  const price = String(form.price).trim()
  if (!price) {
    e.price = '价格必填'
  } else if (!Number.isFinite(Number(price)) || Number(price) <= 0) {
    e.price = '价格必须是大于 0 的数字'
  }

  const originalPrice = String(form.original_price).trim()
  if (originalPrice) {
    if (!Number.isFinite(Number(originalPrice)) || Number(originalPrice) < 0) {
      e.original_price = '划线价必须是非负数字'
    }
  }

  const stockText = String(form.stock).trim()
  const stock = Number(stockText)
  if (!stockText || !Number.isInteger(stock) || stock < 0) {
    e.stock = '库存必须是非负整数'
  }

  errors.value = e
  return Object.keys(e).length === 0
}

function buildPayload(): ProductPayload {
  return {
    category_id: Number(form.category_id),
    name: form.name.trim(),
    subtitle: form.subtitle.trim() || null,
    description: form.description.trim() || null,
    main_image: form.main_image.trim() || null,
    price: toMoney(form.price),
    original_price: String(form.original_price).trim() ? toMoney(form.original_price) : null,
    stock: Math.floor(Number(form.stock)),
    unit: form.unit.trim() || '件',
    status: form.status,
  }
}

async function submit() {
  if (!validate()) return
  submitting.value = true
  try {
    if (mode.value === 'create') {
      await adminApi.createProduct(buildPayload())
      toast.success('商品已创建')
    } else if (editingId.value !== null) {
      await adminApi.updateProduct(editingId.value, buildPayload())
      toast.success('商品已更新')
    }
    modalOpen.value = false
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '保存失败')
  } finally {
    submitting.value = false
  }
}

/* ------------------------------------------------------------
   图片上传
   ------------------------------------------------------------ */

const fileInput = ref<HTMLInputElement | null>(null)
const uploading = ref(false)

async function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  uploading.value = true
  try {
    const res = await fileApi.upload(file, 'product')
    form.main_image = res.url
    toast.success('图片已上传')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '图片上传失败')
  } finally {
    uploading.value = false
    // 清空 input，否则连续选同一个文件不会再触发 change
    input.value = ''
  }
}

/* ------------------------------------------------------------
   行内操作
   ------------------------------------------------------------ */

async function toggleStatus(row: AdminProduct) {
  const next: 0 | 1 = row.status === 1 ? 0 : 1
  try {
    await adminApi.setProductStatus(row.id, next)
    toast.success(next === 1 ? '已上架' : '已下架')
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '操作失败')
  }
}

const deleteTarget = ref<AdminProduct | null>(null)
const deleting = ref(false)

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await adminApi.deleteProduct(deleteTarget.value.id)
    toast.success('商品已删除')
    deleteTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '删除失败')
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  loadCategories()
  load()
})
</script>

<template>
  <div class="space-y-5">
    <!-- ---------- 筛选栏 ---------- -->
    <div class="flex flex-wrap items-end gap-3">
      <div class="w-full sm:w-56">
        <label class="field-label">关键词</label>
        <input
          v-model="filters.keyword"
          class="field field-boxed"
          type="text"
          placeholder="商品名"
          @keyup.enter="applyFilters"
        />
      </div>

      <div class="w-full sm:w-44">
        <label class="field-label">分类</label>
        <select v-model.number="filters.categoryId" class="field field-boxed">
          <option value="">全部分类</option>
          <option v-for="c in categoryOptions" :key="c.id" :value="c.id">{{ c.label }}</option>
        </select>
      </div>

      <div class="w-full sm:w-36">
        <label class="field-label">状态</label>
        <select v-model.number="filters.status" class="field field-boxed">
          <option value="">全部</option>
          <option :value="1">上架</option>
          <option :value="0">下架</option>
        </select>
      </div>

      <button class="btn btn-outline" @click="applyFilters">搜索</button>

      <button class="btn btn-primary sm:ml-auto" @click="openCreate">新增商品</button>
    </div>

    <!-- ---------- 表格 ---------- -->
    <div class="card overflow-x-auto">
      <LoadingBlock v-if="loading" variant="row" :count="6" />

      <EmptyState
        v-else-if="!list.length"
        title="没有匹配的商品"
        description="换个关键词或分类试试，也可以直接新增一个商品。"
        action-text="新增商品"
        @action="openCreate"
      />

      <table v-else class="table min-w-[920px]">
        <thead>
          <tr>
            <th class="w-14">ID</th>
            <th class="w-16">图</th>
            <th>商品名</th>
            <th>分类</th>
            <th class="w-28">价格</th>
            <th class="w-20">库存</th>
            <th class="w-20">销量</th>
            <th class="w-20">状态</th>
            <th class="w-44">操作</th>
          </tr>
        </thead>

        <tbody>
          <tr
            v-for="row in list"
            :key="row.id"
            :class="row.is_deleted ? 'opacity-45' : ''"
          >
            <td class="tnum text-ink-3">{{ row.id }}</td>

            <td>
              <AppImage
                :src="row.main_image"
                :seed="row.name"
                :alt="row.name"
                aspect="none"
                class="w-10 h-10"
              />
            </td>

            <td>
              <p class="line-clamp-2 leading-snug">{{ row.name }}</p>
              <span v-if="row.is_deleted" class="tag tag-muted mt-1">已删除</span>
            </td>

            <td class="text-ink-2 text-xs">
              {{ categoryOptions.find((c) => c.id === row.category_id)?.label.trim() ?? '—' }}
            </td>

            <td>
              <MoneyText :value="row.price" size="sm" />
              <div v-if="row.original_price" class="mt-0.5">
                <MoneyText :value="row.original_price" strike size="sm" />
              </div>
            </td>

            <!-- 库存 ≤ 10 才用 accent：这是运营唯一必须一眼看到的一列 -->
            <td class="tnum" :class="row.stock <= 10 ? 'text-accent font-medium' : 'text-ink-2'">
              {{ row.stock }}
            </td>

            <td class="tnum text-ink-2">{{ row.sales }}</td>

            <td>
              <!-- 「已删除」只在商品名旁边打一次，状态列不再重复 -->
              <span class="tag" :class="row.status === 1 ? 'tag-success' : 'tag-muted'">
                {{ row.status === 1 ? '上架' : '下架' }}
              </span>
            </td>

            <td>
              <div class="flex items-center gap-1">
                <button
                  class="btn btn-ghost btn-sm"
                  :disabled="row.is_deleted === 1"
                  @click="openEdit(row)"
                >
                  编辑
                </button>
                <button
                  class="btn btn-ghost btn-sm"
                  :disabled="row.is_deleted === 1"
                  @click="toggleStatus(row)"
                >
                  {{ row.status === 1 ? '下架' : '上架' }}
                </button>
                <button
                  class="btn btn-ghost btn-sm text-accent"
                  :disabled="row.is_deleted === 1"
                  @click="deleteTarget = row"
                >
                  删除
                </button>
              </div>
            </td>
          </tr>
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

    <!-- ---------- 新增 / 编辑模态 ---------- -->
    <Teleport to="body">
      <Transition name="fade">
        <div
          v-if="modalOpen"
          class="fixed inset-0 z-[120] flex items-start justify-center p-4 bg-ink/32 backdrop-blur-[2px] overflow-y-auto"
          @click.self="closeModal"
        >
          <div class="w-full max-w-[720px] my-6 bg-paper border border-rule">
            <div class="px-6 py-4 border-b border-rule flex items-center justify-between">
              <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">
                {{ mode === 'create' ? '新增商品' : '编辑商品' }}
              </h2>
              <button class="btn btn-ghost btn-sm" @click="closeModal">关闭</button>
            </div>

            <div class="px-6 py-5 space-y-4">
              <p v-if="formLoading" class="text-xs text-ink-3">正在加载商品详情…</p>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div class="sm:col-span-2">
                  <label class="field-label">商品名 *</label>
                  <input v-model="form.name" class="field field-boxed" type="text" placeholder="例如：云杉木手冲咖啡壶" />
                  <p v-if="errors.name" class="field-error">{{ errors.name }}</p>
                </div>

                <div class="sm:col-span-2">
                  <label class="field-label">副标题</label>
                  <input v-model="form.subtitle" class="field field-boxed" type="text" placeholder="选填，列表页的一句话卖点" />
                </div>

                <div>
                  <label class="field-label">分类 *</label>
                  <select v-model.number="form.category_id" class="field field-boxed">
                    <option value="">请选择</option>
                    <option v-for="c in categoryOptions" :key="c.id" :value="c.id">{{ c.label }}</option>
                  </select>
                  <p v-if="errors.category_id" class="field-error">{{ errors.category_id }}</p>
                </div>

                <div>
                  <label class="field-label">状态</label>
                  <select v-model.number="form.status" class="field field-boxed">
                    <option :value="1">上架</option>
                    <option :value="0">下架</option>
                  </select>
                </div>

                <div>
                  <label class="field-label">价格（元）*</label>
                  <input v-model="form.price" class="field field-boxed" type="number" min="0.01" step="0.01" placeholder="0.00" />
                  <p v-if="errors.price" class="field-error">{{ errors.price }}</p>
                </div>

                <div>
                  <label class="field-label">划线价（元）</label>
                  <input v-model="form.original_price" class="field field-boxed" type="number" min="0" step="0.01" placeholder="选填" />
                  <p v-if="errors.original_price" class="field-error">{{ errors.original_price }}</p>
                </div>

                <div>
                  <label class="field-label">库存 *</label>
                  <input v-model="form.stock" class="field field-boxed" type="number" min="0" step="1" placeholder="0" />
                  <p v-if="errors.stock" class="field-error">{{ errors.stock }}</p>
                </div>

                <div>
                  <label class="field-label">单位</label>
                  <input v-model="form.unit" class="field field-boxed" type="text" placeholder="件 / 套 / 盒" />
                </div>

                <div class="sm:col-span-2">
                  <label class="field-label">主图 URL</label>
                  <div class="flex items-center gap-2">
                    <input v-model="form.main_image" class="field field-boxed flex-1" type="text" placeholder="https://…（留空自动生成占位图）" />
                    <button
                      class="btn btn-outline btn-sm shrink-0"
                      type="button"
                      :disabled="uploading"
                      @click="fileInput?.click()"
                    >
                      {{ uploading ? '上传中…' : '上传' }}
                    </button>
                    <!-- 必须用隐藏的 file input：手写 upload 无法处理文件选择 -->
                    <input ref="fileInput" type="file" accept="image/*" class="hidden" @change="onFileChange" />
                  </div>
                  <div v-if="form.main_image" class="mt-2 flex items-center gap-3">
                    <AppImage :src="form.main_image" seed="preview" aspect="none" class="w-14 h-14" />
                    <span class="text-xs text-ink-3">预览</span>
                  </div>
                </div>

                <div class="sm:col-span-2">
                  <label class="field-label">描述</label>
                  <textarea
                    v-model="form.description"
                    class="field field-boxed min-h-[96px]"
                    placeholder="商品详情描述"
                  />
                </div>
              </div>
            </div>

            <div class="px-6 py-4 bg-paper-2 border-t border-rule flex justify-end gap-2">
              <button class="btn btn-ghost btn-sm" :disabled="submitting" @click="closeModal">取消</button>
              <button class="btn btn-primary btn-sm" :disabled="submitting || formLoading" @click="submit">
                {{ submitting ? '保存中…' : mode === 'create' ? '创建商品' : '保存修改' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- ---------- 删除二次确认 ---------- -->
    <ConfirmDialog
      :open="deleteTarget !== null"
      title="删除商品"
      :description="`确认删除「${deleteTarget?.name ?? ''}」？这是软删除，历史订单仍可追溯，但商品会从前台消失。`"
      confirm-text="删除"
      danger
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />
  </div>
</template>
