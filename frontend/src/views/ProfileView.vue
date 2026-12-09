<script setup lang="ts">
/**
 * 个人中心。
 *
 * 资料页的关键点不是表单，而是「保存后必须同步 store」。
 * header 上的昵称/头像直接读 userStore，只更新本地 profile 的话
 * 用户会觉得"保存了但没生效"。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, fileApi, userApi } from '@/api'
import type { ProfilePayload, User } from '@/types'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import AppImage from '@/components/AppImage.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import LoadingBlock from '@/components/LoadingBlock.vue'
import { formatDate, formatDateTime } from '@/utils/format'

const router = useRouter()
const userStore = useUserStore()

const profile = ref<User | null>(null)
const loading = ref(true)
const saving = ref(false)
const uploading = ref(false)
const logoutOpen = ref(false)

const form = reactive<{ nickname: string; email: string; avatar: string | null }>({
  nickname: '',
  email: '',
  avatar: null,
})

const emailError = ref('')
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const fileInput = ref<HTMLInputElement | null>(null)

const roleLabel = computed(() => (profile.value?.role === 'admin' ? '管理员' : '普通用户'))
const roleTone = computed(() => (profile.value?.role === 'admin' ? 'tag-accent-soft' : 'tag-muted'))

async function load() {
  loading.value = true
  try {
    const data = await userApi.getProfile()
    profile.value = data
    form.nickname = data.nickname ?? ''
    form.email = data.email
    form.avatar = data.avatar
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '加载资料失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)

/** 选图后立刻上传拿 url —— 不把 File 存着等提交，表单提交只传字符串 url */
async function onAvatarChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  uploading.value = true
  try {
    const res = await fileApi.upload(file, 'avatar')
    form.avatar = res.url
    toast.success('头像已上传，保存后生效')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '头像上传失败')
  } finally {
    uploading.value = false
    // 清空 input，否则连续选同一张图不会触发 change
    input.value = ''
  }
}

async function save() {
  emailError.value = ''
  if (!form.email.trim()) {
    emailError.value = '请输入邮箱'
    return
  }
  if (!EMAIL_RE.test(form.email.trim())) {
    emailError.value = '请输入有效的邮箱地址'
    return
  }

  saving.value = true
  try {
    const payload: ProfilePayload = {
      nickname: form.nickname.trim(),
      email: form.email.trim(),
    }
    // avatar 为 null 时不要下发，避免后端把 null 强转成字符串 "null"
    if (form.avatar) payload.avatar = form.avatar

    const updated = await userApi.updateProfile(payload)
    profile.value = updated
    // 同步 store：header 的昵称和头像靠它更新
    userStore.updateUser(updated)
    toast.success('资料已保存')
  } catch (err) {
    toast.error(err instanceof ApiError ? err.message : '保存失败')
  } finally {
    saving.value = false
  }
}

async function handleLogout() {
  await userStore.logout()
  logoutOpen.value = false
  toast.success('已退出登录')
  await router.push({ name: 'home' })
}
</script>

<template>
  <div class="mx-auto max-w-[1080px] px-6 py-10 md:py-14">
    <p class="eyebrow">Account</p>
    <h1 class="section-title mt-2">个人中心</h1>

    <div class="mt-8 grid gap-6 md:grid-cols-[300px_1fr] md:items-start">
      <!-- 左：信息卡 -->
      <aside class="card p-6 reveal">
        <LoadingBlock v-if="loading" variant="text" :count="4" />

        <template v-else-if="profile">
          <div class="w-20">
            <AppImage
              :src="profile.avatar"
              :seed="profile.username"
              :alt="profile.nickname ?? profile.username"
              aspect="square"
            />
          </div>

          <p class="mt-4 font-display text-lg font-semibold tracking-[-0.01em]">
            {{ profile.nickname || profile.username }}
          </p>
          <p class="mt-0.5 text-sm text-ink-3">{{ profile.email }}</p>

          <span class="tag mt-3" :class="roleTone">{{ roleLabel }}</span>

          <hr class="rule my-5" />

          <dl class="space-y-2.5 text-sm">
            <div class="flex items-center justify-between gap-3">
              <dt class="text-ink-3">用户名</dt>
              <dd class="text-ink tnum">{{ profile.username }}</dd>
            </div>
            <div class="flex items-center justify-between gap-3">
              <dt class="text-ink-3">注册时间</dt>
              <dd class="text-ink tnum">{{ formatDate(profile.created_at) }}</dd>
            </div>
          </dl>

          <RouterLink to="/profile/addresses" class="btn btn-outline btn-sm btn-block mt-5">
            管理收货地址
          </RouterLink>
        </template>
      </aside>

      <!-- 右：编辑表单 + 账号安全 -->
      <div class="space-y-6">
        <section class="card p-6 md:p-8 reveal">
          <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">编辑资料</h2>
          <p class="mt-1 text-sm text-ink-3">昵称与头像会展示在评价和订单里。</p>

          <LoadingBlock v-if="loading" variant="text" :count="3" />

          <form v-else class="mt-6 space-y-7" novalidate @submit.prevent="save">
            <div>
              <label class="field-label" for="pf-nickname">昵称</label>
              <input
                id="pf-nickname"
                v-model="form.nickname"
                class="field"
                type="text"
                maxlength="20"
                placeholder="给自己取个名字"
              />
            </div>

            <div>
              <label class="field-label" for="pf-email">邮箱</label>
              <input
                id="pf-email"
                v-model="form.email"
                class="field"
                type="email"
                autocomplete="email"
                placeholder="you@example.com"
                @input="emailError = ''"
              />
              <p v-if="emailError" class="field-error">{{ emailError }}</p>
            </div>

            <div>
              <span class="field-label">头像</span>
              <div class="flex items-center gap-4">
                <div class="w-16 shrink-0">
                  <AppImage
                    :src="form.avatar"
                    :seed="profile?.username ?? 'novamall'"
                    :alt="form.nickname || '头像预览'"
                    aspect="square"
                  />
                </div>
                <div>
                  <button
                    type="button"
                    class="btn btn-outline btn-sm"
                    :disabled="uploading"
                    @click="fileInput?.click()"
                  >
                    {{ uploading ? '上传中…' : '更换头像' }}
                  </button>
                  <p class="mt-1.5 text-xs text-ink-3">支持 JPG / PNG，建议正方形</p>
                </div>
              </div>
              <input
                ref="fileInput"
                type="file"
                accept="image/*"
                class="hidden"
                @change="onAvatarChange"
              />
            </div>

            <div class="pt-1">
              <button type="submit" class="btn btn-accent" :disabled="saving">
                {{ saving ? '保存中…' : '保存修改' }}
              </button>
            </div>
          </form>
        </section>

        <!-- 账号安全 -->
        <section class="card p-6 md:p-8 reveal">
          <h2 class="font-display text-lg font-semibold tracking-[-0.01em]">账号安全</h2>

          <dl class="mt-5 divide-y divide-rule text-sm">
            <div class="flex items-center justify-between gap-4 py-3">
              <dt class="text-ink-3">账号角色</dt>
              <dd><span class="tag" :class="roleTone">{{ roleLabel }}</span></dd>
            </div>
            <div class="flex items-center justify-between gap-4 py-3">
              <dt class="text-ink-3">上次登录</dt>
              <dd class="text-ink tnum">
                {{ profile?.last_login_at ? formatDateTime(profile.last_login_at) : '暂无记录' }}
              </dd>
            </div>
            <div class="flex items-center justify-between gap-4 py-3">
              <dt class="text-ink-3">账号状态</dt>
              <dd class="text-ink">正常</dd>
            </div>
          </dl>

          <div class="mt-5 flex flex-wrap gap-3">
            <button class="btn btn-outline btn-sm" @click="logoutOpen = true">退出登录</button>
          </div>
        </section>
      </div>
    </div>

    <ConfirmDialog
      :open="logoutOpen"
      title="退出登录"
      description="退出后需要重新输入账号密码才能继续下单和管理订单。"
      confirm-text="退出"
      danger
      @confirm="handleLogout"
      @cancel="logoutOpen = false"
    />
  </div>
</template>
