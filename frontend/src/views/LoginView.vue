<script setup lang="ts">
/**
 * 登录页。
 *
 * 这里刻意不用 store 的 loading 做按钮态：store.loading 是全局的，
 * 同页面出现两个表单时会互相干扰。页面自己维护 submitting 更可靠。
 */
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const form = reactive({ username: '', password: '' })
const errors = reactive<{ username: string; password: string }>({ username: '', password: '' })
const showPassword = ref(false)
const submitting = ref(false)
/** 后端返回的原文错误（用户名或密码错误 / 登录失败次数过多），原样展示给用户 */
const serverError = ref('')

const canSubmit = computed(
  () => form.username.trim() !== '' && form.password !== '' && !submitting.value,
)

function validate(): boolean {
  errors.username = form.username.trim() ? '' : '请输入用户名'
  errors.password = form.password ? '' : '请输入密码'
  return !errors.username && !errors.password
}

/** 演示账号一键填入：练习项目里这能省掉大量手动输入 */
function fillAccount(username: string, password: string) {
  form.username = username
  form.password = password
  errors.username = ''
  errors.password = ''
  serverError.value = ''
}

async function submit() {
  serverError.value = ''
  if (!validate()) return

  submitting.value = true
  try {
    await userStore.login(form.username.trim(), form.password)
    toast.success('登录成功')

    // 路由守卫拦截时会带上 redirect，登录后要回到用户原本想去的页面
    const redirect = route.query.redirect
    if (typeof redirect === 'string' && redirect) {
      await router.replace(redirect)
    } else {
      await router.replace({ name: 'home' })
    }
  } catch (err) {
    // ApiError 的 message 就是后端文案，必须原样透出，
    // 否则用户看到"登录失败"根本不知道是密码错了还是被限流了
    serverError.value = err instanceof ApiError ? err.message : '登录失败，请稍后重试'
    toast.error(serverError.value)
  } finally {
    submitting.value = false
  }
}

const demoAccounts = [
  { username: 'admin', password: 'admin123', role: '管理员' },
  { username: 'zhangsan', password: 'user123', role: '普通用户' },
]
</script>

<template>
  <div class="mx-auto w-full max-w-[420px] px-6 py-14 md:py-20">
    <!-- 品牌区：与全站一致的方块 + 衬线字标 -->
    <div class="reveal flex items-center gap-2.5">
      <span class="w-2.5 h-2.5 bg-accent" />
      <span
        class="font-display text-[19px] font-semibold tracking-[-0.01em] leading-none"
        style="font-variation-settings: 'WONK' 1"
      >
        NOVAMALL
      </span>
    </div>

    <h1 class="reveal section-title mt-7">欢迎回来</h1>
    <p class="reveal mt-2 text-sm text-ink-3">登录后可查看订单、收货地址与优惠券。</p>

    <form class="reveal mt-9 space-y-7" novalidate @submit.prevent="submit">
      <!-- 后端错误横幅：比 toast 更持久，用户回看表单时还在 -->
      <p
        v-if="serverError"
        class="bg-accent-soft text-accent text-sm px-3.5 py-2.5 rounded-[2px]"
        role="alert"
      >
        {{ serverError }}
      </p>

      <div>
        <label class="field-label" for="login-username">用户名</label>
        <input
          id="login-username"
          v-model="form.username"
          class="field"
          type="text"
          autocomplete="username"
          placeholder="请输入用户名"
          @input="errors.username = ''"
        />
        <p v-if="errors.username" class="field-error">{{ errors.username }}</p>
      </div>

      <div>
        <label class="field-label" for="login-password">密码</label>
        <div class="relative">
          <input
            id="login-password"
            v-model="form.password"
            class="field pr-14"
            :type="showPassword ? 'text' : 'password'"
            autocomplete="current-password"
            placeholder="请输入密码"
            @input="errors.password = ''"
          />
          <button
            type="button"
            class="absolute right-0 top-1/2 -translate-y-1/2 text-xs text-ink-3 hover:text-ink transition-colors"
            @click="showPassword = !showPassword"
          >
            {{ showPassword ? '隐藏' : '显示' }}
          </button>
        </div>
        <p v-if="errors.password" class="field-error">{{ errors.password }}</p>
      </div>

      <button type="submit" class="btn btn-accent btn-lg btn-block" :disabled="!canSubmit">
        {{ submitting ? '登录中…' : '登录' }}
      </button>
    </form>

    <p class="mt-6 text-sm text-ink-3">
      还没有账号？
      <RouterLink to="/register" class="text-ink underline decoration-rule-strong hover:decoration-accent transition-colors">
        立即注册
      </RouterLink>
    </p>

    <!-- 演示账号：点击即填入，方便快速体验不同角色的界面 -->
    <div class="reveal card-flat mt-9 p-4">
      <p class="eyebrow">演示账号 · 点击填入</p>
      <div class="mt-3 divide-y divide-rule">
        <button
          v-for="acc in demoAccounts"
          :key="acc.username"
          type="button"
          class="w-full flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0 text-left hover:text-accent transition-colors"
          @click="fillAccount(acc.username, acc.password)"
        >
          <span class="flex items-center gap-2">
            <span class="tnum text-sm text-ink">{{ acc.username }}</span>
            <span class="text-ink-4">/</span>
            <span class="tnum text-sm text-ink-3">{{ acc.password }}</span>
          </span>
          <span class="tag tag-muted">{{ acc.role }}</span>
        </button>
      </div>
    </div>
  </div>
</template>
