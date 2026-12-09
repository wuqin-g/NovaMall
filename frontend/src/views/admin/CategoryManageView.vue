<script setup lang="ts">
/**
 * 分类管理（两级）。
 *
 * 表结构只有两级，所以不做通用树组件 —— 拍平成带 depth 的行渲染，
 * 比递归组件好读也好调样式。
 *
 * 删除是有真实约束的操作：分类下有商品或子分类时后端返回 3005，
 * 这里必须把后端的原话透出来（"该分类下还有 3 个商品，无法删除"），
 * 只说"删除失败"会让人完全不知道该先做什么。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ApiError, adminApi } from '@/api'
import type { CategoryFlat } from '@/types'
import LoadingBlock from '@/components/LoadingBlock.vue'
import EmptyState from '@/components/EmptyState.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { toast } from '@/utils/toast'

/* ------------------------------------------------------------
   列表
   ------------------------------------------------------------ */

const tree = ref<CategoryFlat[]>([])
const loading = ref(false)

interface FlatRow {
  node: CategoryFlat
  depth: number
}

/** 排序值越大越靠前，父子分别排序 */
function sortTree(nodes: CategoryFlat[]) {
  nodes.sort((a, b) => b.sort_order - a.sort_order)
  nodes.forEach((n) => {
    if (n.children?.length) sortTree(n.children)
  })
}

const rows = computed<FlatRow[]>(() => {
  const out: FlatRow[] = []
  for (const top of tree.value) {
    out.push({ node: top, depth: 0 })
    for (const child of top.children ?? []) out.push({ node: child, depth: 1 })
  }
  return out
})

/** 作为父分类的候选：只有顶级分类能当父级（严格两级） */
const topLevelOptions = computed(() =>
  tree.value.filter((c) => c.id !== editingId.value),
)

async function load() {
  loading.value = true
  try {
    const data = await adminApi.listCategories()
    sortTree(data)
    tree.value = data
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载分类失败')
  } finally {
    loading.value = false
  }
}

/* ------------------------------------------------------------
   新增 / 编辑模态
   ------------------------------------------------------------ */

interface CategoryForm {
  name: string
  parent_id: number | null
  sort_order: string
  icon: string
  is_active: number
}

const emptyForm = (): CategoryForm => ({
  name: '',
  parent_id: null,
  sort_order: '0',
  icon: '',
  is_active: 1,
})

const modalOpen = ref(false)
const editingId = ref<number | null>(null)
const form = reactive<CategoryForm>(emptyForm())
const errors = ref<Record<string, string>>({})
const submitting = ref(false)

function openCreate(parent: CategoryFlat | null = null) {
  editingId.value = null
  Object.assign(form, emptyForm(), { parent_id: parent?.id ?? null })
  errors.value = {}
  modalOpen.value = true
}

function openEdit(node: CategoryFlat) {
  editingId.value = node.id
  Object.assign(form, emptyForm(), {
    name: node.name,
    parent_id: node.parent_id,
    sort_order: String(node.sort_order),
    icon: node.icon ?? '',
    is_active: node.is_active,
  })
  errors.value = {}
  modalOpen.value = true
}

function closeModal() {
  if (submitting.value) return
  modalOpen.value = false
}

function validate(): boolean {
  const e: Record<string, string> = {}
  if (!form.name.trim()) e.name = '分类名必填'

  const sort = Number(form.sort_order)
  if (form.sort_order.trim() && (Number.isNaN(sort) || !Number.isInteger(sort))) {
    e.sort_order = '排序值必须是整数'
  }

  errors.value = e
  return Object.keys(e).length === 0
}

async function submit() {
  if (!validate()) return
  submitting.value = true
  try {
    if (editingId.value === null) {
      await adminApi.createCategory({
        parent_id: form.parent_id,
        name: form.name.trim(),
        icon: form.icon.trim() || null,
        sort_order: Number(form.sort_order) || 0,
        is_active: form.is_active,
      })
      toast.success('分类已创建')
    } else {
      // mock/后端的更新接口不接受 parent_id —— 分类迁移会牵动已有商品，不做
      await adminApi.updateCategory(editingId.value, {
        name: form.name.trim(),
        icon: form.icon.trim() || null,
        sort_order: Number(form.sort_order) || 0,
        is_active: form.is_active,
      })
      toast.success('分类已更新')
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
   删除
   ------------------------------------------------------------ */

const deleteTarget = ref<CategoryFlat | null>(null)
const deleting = ref(false)

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await adminApi.deleteCategory(deleteTarget.value.id)
    toast.success('分类已删除')
    deleteTarget.value = null
    await load()
  } catch (err) {
    // 3005 = 分类下还有商品或子分类。后端的文案已经说明了原因，直接透传
    if (err instanceof ApiError && err.code === 3005) {
      toast.error(`无法删除：${err.message}`)
    } else {
      toast.error(err instanceof ApiError ? err.message : '删除失败')
    }
  } finally {
    deleting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-5">
    <!-- ---------- 工具栏 ---------- -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <p class="text-xs text-ink-3">
        两级分类：父分类下可挂子分类。排序值越大越靠前，同级之间按它降序排列。
      </p>
      <button class="btn btn-primary" @click="openCreate(null)">新增顶级分类</button>
    </div>

    <!-- ---------- 表格 ---------- -->
    <div class="card overflow-x-auto">
      <LoadingBlock v-if="loading" variant="row" :count="6" />

      <EmptyState
        v-else-if="!rows.length"
        title="还没有分类"
        description="先建一个顶级分类，再往里挂子分类。"
        action-text="新增顶级分类"
        @action="openCreate(null)"
      />

      <table v-else class="table min-w-[760px]">
        <thead>
          <tr>
            <th class="w-16">ID</th>
            <th>名称</th>
            <th class="w-24">排序值</th>
            <th class="w-24">状态</th>
            <th class="w-64">操作</th>
          </tr>
        </thead>

        <tbody>
          <tr v-for="row in rows" :key="row.node.id">
            <td class="tnum text-ink-3">{{ row.node.id }}</td>

            <td>
              <!-- 子分类用缩进 + 连接符表达层级，比画虚线树省事且清晰 -->
              <span
                :style="{ paddingLeft: `${row.depth * 20}px` }"
                :class="row.depth === 0 ? 'font-semibold text-ink' : 'text-ink-2'"
              >
                <span v-if="row.depth > 0" class="text-ink-4 mr-1.5 select-none">└</span>
                {{ row.node.name }}
              </span>
              <span v-if="row.depth === 0" class="tag tag-muted ml-2">父分类</span>
            </td>

            <td class="tnum text-ink-2">{{ row.node.sort_order }}</td>

            <td>
              <span class="tag" :class="row.node.is_active === 1 ? 'tag-success' : 'tag-muted'">
                {{ row.node.is_active === 1 ? '启用' : '停用' }}
              </span>
            </td>

            <td>
              <div class="flex items-center gap-1">
                <button class="btn btn-ghost btn-sm" @click="openEdit(row.node)">编辑</button>
                <!-- 只有顶级分类能加子分类，避免出现三级 -->
                <button
                  v-if="row.depth === 0"
                  class="btn btn-ghost btn-sm"
                  @click="openCreate(row.node)"
                >
                  新增子分类
                </button>
                <button
                  class="btn btn-ghost btn-sm text-accent"
                  @click="deleteTarget = row.node"
                >
                  删除
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ---------- 新增 / 编辑模态 ---------- -->
    <Teleport to="body">
      <Transition name="fade">
        <div
          v-if="modalOpen"
          class="fixed inset-0 z-[120] flex items-start justify-center p-4 bg-ink/32 backdrop-blur-[2px] overflow-y-auto"
          @click.self="closeModal"
        >
          <div class="w-full max-w-[520px] my-6 bg-paper border border-rule">
            <div class="px-6 py-4 border-b border-rule">
              <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">
                {{ editingId === null ? '新增分类' : '编辑分类' }}
              </h2>
            </div>

            <div class="px-6 py-5 space-y-4">
              <div>
                <label class="field-label">分类名 *</label>
                <input v-model="form.name" class="field field-boxed" type="text" placeholder="例如：咖啡器具" />
                <p v-if="errors.name" class="field-error">{{ errors.name }}</p>
              </div>

              <div>
                <label class="field-label">父分类</label>
                <!-- 编辑时禁用：分类迁移会让已挂在该分类下的商品失去归属 -->
                <select
                  v-model.number="form.parent_id"
                  class="field field-boxed"
                  :disabled="editingId !== null"
                >
                  <option :value="null">顶级分类</option>
                  <option v-for="c in topLevelOptions" :key="c.id" :value="c.id">{{ c.name }}</option>
                </select>
                <p class="mt-1 text-xs text-ink-3">
                  {{ editingId !== null ? '编辑时不可更改父分类' : '选择「顶级分类」则创建为父分类' }}
                </p>
              </div>

              <div>
                <label class="field-label">排序值</label>
                <input v-model="form.sort_order" class="field field-boxed" type="number" step="1" placeholder="0" />
                <p class="mt-1 text-xs text-ink-3">数值越大越靠前</p>
                <p v-if="errors.sort_order" class="field-error">{{ errors.sort_order }}</p>
              </div>

              <div>
                <label class="field-label">图标 URL</label>
                <input v-model="form.icon" class="field field-boxed" type="text" placeholder="选填" />
              </div>

              <div>
                <label class="field-label">状态</label>
                <select v-model.number="form.is_active" class="field field-boxed">
                  <option :value="1">启用</option>
                  <option :value="0">停用</option>
                </select>
              </div>
            </div>

            <div class="px-6 py-4 bg-paper-2 border-t border-rule flex justify-end gap-2">
              <button class="btn btn-ghost btn-sm" :disabled="submitting" @click="closeModal">取消</button>
              <button class="btn btn-primary btn-sm" :disabled="submitting" @click="submit">
                {{ submitting ? '保存中…' : '保存' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- ---------- 删除二次确认 ---------- -->
    <ConfirmDialog
      :open="deleteTarget !== null"
      title="删除分类"
      :description="`确认删除「${deleteTarget?.name ?? ''}」？如果该分类下还有商品或子分类，系统会拒绝删除。`"
      confirm-text="删除"
      danger
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />
  </div>
</template>
