<script setup lang="ts">
/**
 * 用户管理。
 *
 * 有一条保护必须写在 UI 上：管理员不能禁用自己。
 * 不做这个判断，一个手快的管理员会把自己锁在系统外面，
 * 而且这个错误在测试环境往往测不出来（只有 admin 一个账号）。
 */
import { onMounted, reactive, ref } from 'vue'
import { ApiError, adminApi } from '@/api'
import type { User } from '@/types'
import { useUserStore } from '@/stores/user'
import AppImage from '@/components/AppImage.vue'
import StatusTag from '@/components/StatusTag.vue'
import Pagination from '@/components/Pagination.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import EmptyState from '@/components/EmptyState.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { formatDate } from '@/utils/format'
import { toast } from '@/utils/toast'

const userStore = useUserStore()

const filters = reactive({
  keyword: '',
  status: '' as number | '',
})

const page = ref(1)
const size = ref(10)
const list = ref<User[]>([])
const total = ref(0)
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await adminApi.listUsers({
      page: page.value,
      size: size.value,
      keyword: filters.keyword.trim() || undefined,
      status: filters.status === '' ? undefined : filters.status,
    })
    list.value = res.items
    total.value = res.total
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载用户失败')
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

/** 当前登录的管理员自己 —— 禁用按钮要对他永远保持禁用 */
function isSelf(row: User): boolean {
  return userStore.user?.id === row.id
}

/* ------------------------------------------------------------
   启用 / 禁用
   ------------------------------------------------------------ */

const statusTarget = ref<User | null>(null)
const saving = ref(false)

/** 禁用影响用户能否登录，必须二次确认；启用是"恢复"操作，直接执行 */
function requestToggle(row: User) {
  if (isSelf(row)) return
  if (row.status === 1) {
    statusTarget.value = row
  } else {
    void setStatus(row, 1)
  }
}

async function setStatus(row: User, status: 0 | 1) {
  saving.value = true
  try {
    await adminApi.setUserStatus(row.id, status)
    toast.success(status === 1 ? '已启用该用户' : '已禁用该用户')
    statusTarget.value = null
    await load()
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '操作失败')
  } finally {
    saving.value = false
  }
}

async function confirmDisable() {
  if (!statusTarget.value) return
  await setStatus(statusTarget.value, 0)
}

onMounted(load)
</script>

<template>
  <div class="space-y-5">
    <!-- ---------- 筛选栏 ---------- -->
    <div class="flex flex-wrap items-end gap-3">
      <div class="w-full sm:w-64">
        <label class="field-label">关键词</label>
        <input
          v-model="filters.keyword"
          class="field field-boxed"
          type="text"
          placeholder="用户名 / 邮箱 / 昵称"
          @keyup.enter="applyFilters"
        />
      </div>

      <div class="w-full sm:w-36">
        <label class="field-label">状态</label>
        <select v-model.number="filters.status" class="field field-boxed">
          <option value="">全部</option>
          <option :value="1">正常</option>
          <option :value="0">已禁用</option>
        </select>
      </div>

      <button class="btn btn-outline" @click="applyFilters">查询</button>
    </div>

    <!-- ---------- 表格 ---------- -->
    <div class="card overflow-x-auto">
      <LoadingBlock v-if="loading" variant="row" :count="6" />

      <EmptyState
        v-else-if="!list.length"
        title="没有匹配的用户"
        description="换个关键词或状态再试一次。"
      />

      <table v-else class="table min-w-[880px]">
        <thead>
          <tr>
            <th class="w-14">ID</th>
            <th class="w-16">头像</th>
            <th>用户名</th>
            <th>昵称</th>
            <th>邮箱</th>
            <th class="w-24">角色</th>
            <th class="w-20">状态</th>
            <th class="w-32">注册时间</th>
            <th class="w-24">操作</th>
          </tr>
        </thead>

        <tbody>
          <tr v-for="row in list" :key="row.id" :class="row.status === 0 ? 'opacity-45' : ''">
            <td class="tnum text-ink-3">{{ row.id }}</td>

            <td>
              <AppImage
                :src="row.avatar"
                :seed="row.username"
                :alt="row.username"
                aspect="none"
                class="w-9 h-9"
              />
            </td>

            <td class="text-ink font-medium">
              {{ row.username }}
              <span v-if="isSelf(row)" class="tag tag-info ml-2">我</span>
            </td>

            <td class="text-ink-2">{{ row.nickname || '—' }}</td>

            <td class="text-ink-2 text-xs">{{ row.email }}</td>

            <td>
              <StatusTag
                :label="row.role === 'admin' ? '管理员' : '普通用户'"
                :tone="row.role === 'admin' ? 'ink' : 'muted'"
              />
            </td>

            <td>
              <StatusTag
                :label="row.status === 1 ? '正常' : '已禁用'"
                :tone="row.status === 1 ? 'success' : 'muted'"
              />
            </td>

            <td class="tnum text-xs text-ink-3">{{ formatDate(row.created_at) }}</td>

            <td>
              <button
                class="btn btn-ghost btn-sm"
                :class="row.status === 1 && !isSelf(row) ? 'text-accent' : ''"
                :disabled="isSelf(row)"
                :title="isSelf(row) ? '不能禁用自己的账号' : undefined"
                @click="requestToggle(row)"
              >
                {{ row.status === 1 ? '禁用' : '启用' }}
              </button>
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

    <!-- ---------- 禁用二次确认 ---------- -->
    <ConfirmDialog
      :open="statusTarget !== null"
      title="禁用用户"
      description="禁用后该用户将无法登录、下单。确认要禁用吗？"
      confirm-text="确认禁用"
      danger
      :loading="saving"
      @confirm="confirmDisable"
      @cancel="statusTarget = null"
    />
  </div>
</template>
