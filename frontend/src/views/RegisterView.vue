<script setup lang="ts">
/**
 * 注册页。
 *
 * 校验策略：前端做「能立刻判断的格式校验」（用户名规则、邮箱格式、
 * 密码强度、两次一致），后端做「只有它知道的事实校验」（用户名是否
 * 已被占用）。两者不能互相替代 —— 前端校验是为了体验，后端校验是为了
 * 正确性。所以这里既做前端即时反馈，也要把后端 2001/2002 的错误落到
 * 对应字段上。
 */
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '@/api'
import { useUserStore } from '@/stores/user'
import { toast } from '@/utils/toast'
import {
  MAX_PASSWORD_BYTES,
  MAX_PASSWORD_CN_CHARS,
  MIN_PASSWORD_LENGTH,
  utf8ByteLength,
} from '@/utils/validate'

const router = useRouter()
const userStore = useUserStore()

type FieldKey = 'username' | 'email' | 'password' | 'confirm_password' | 'nickname'

const form = reactive({
  username: '',
  email: '',
  password: '',
  confirm_password: '',
  nickname: '',
})

const errors = reactive<Record<FieldKey, string>>({
  username: '',
  email: '',
  password: '',
  confirm_password: '',
  nickname: '',
})

const showPassword = ref(false)
const submitting = ref(false)
/** 后端整体错误（用户名已存在等），除了落到字段上，也在顶部留一条 */
const serverError = ref('')

const USERNAME_RE = /^[A-Za-z0-9_]{3,50}$/
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** 密码强度：综合长度与字符种类，只做提示不做拦截（真正的下限由后端定） */
const strength = computed<0 | 1 | 2 | 3>(() => {
  const pw = form.password
  if (!pw) return 0
  let score = 0
  if (pw.length >= 8) score += 1
  if (pw.length >= 12) score += 1
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score += 1
  if (/\d/.test(pw)) score += 1
  if (/[^A-Za-z0-9]/.test(pw)) score += 1
  if (score >= 4) return 3
  if (score >= 2) return 2
  return 1
})

const strengthLabel = computed(() => ['', '弱', '中', '强'][strength.value])
const strengthBarClass = computed(() => ['', 'bg-accent', 'bg-warn', 'bg-success'][strength.value])

function check(field: FieldKey) {
  switch (field) {
    case 'username':
      if (!form.username) errors.username = '请输入用户名'
      else if (!USERNAME_RE.test(form.username))
        errors.username = '用户名需 3-50 位，仅限字母、数字、下划线'
      else errors.username = ''
      break
    case 'email':
      if (!form.email) errors.email = '请输入邮箱'
      else if (!EMAIL_RE.test(form.email)) errors.email = '请输入有效的邮箱地址'
      else errors.email = ''
      break
    case 'password':
      if (!form.password) errors.password = '请输入密码'
      else if (form.password.length < MIN_PASSWORD_LENGTH)
        errors.password = `密码至少 ${MIN_PASSWORD_LENGTH} 位`
      else if (utf8ByteLength(form.password) > MAX_PASSWORD_BYTES)
        // 按字节判断，中文 1 字 = 3 字节，24 个中文就到上限了
        errors.password = `密码过长（最多 ${MAX_PASSWORD_BYTES} 字节，中文约 ${MAX_PASSWORD_CN_CHARS} 个字）`
      else errors.password = ''
      // 密码改了要重新比对确认框，否则用户会看到过期的"不一致"
      if (form.confirm_password) check('confirm_password')
      break
    case 'confirm_password':
      if (!form.confirm_password) errors.confirm_password = '请再次输入密码'
      else if (form.confirm_password !== form.password)
        errors.confirm_password = '两次输入的密码不一致'
      else errors.confirm_password = ''
      break
    case 'nickname':
      // 上限 50 对齐后端 users.nickname 的 String(50) 和接口文档
      errors.nickname = form.nickname.length > 50 ? '昵称最多 50 个字符' : ''
      break
  }
}

function validateAll(): boolean {
  ;(['username', 'email', 'password', 'confirm_password', 'nickname'] as FieldKey[]).forEach(check)
  return Object.values(errors).every((e) => !e)
}

async function submit() {
  serverError.value = ''
  if (!validateAll()) return

  submitting.value = true
  try {
    await userStore.register({
      username: form.username.trim(),
      email: form.email.trim(),
      password: form.password,
      confirm_password: form.confirm_password,
      nickname: form.nickname.trim() || undefined,
    })
    toast.success('注册成功，请登录')
    await router.replace({ name: 'login' })
  } catch (err) {
    if (err instanceof ApiError) {
      serverError.value = err.message
      // 把后端的"用户名已存在"精确挂到用户名输入框下，用户才知道改哪里
      if (err.code === 2001) errors.username = err.message
      else if (err.code === 2002) errors.email = err.message
      toast.error(err.message)
    } else {
      serverError.value = '注册失败，请稍后重试'
      toast.error(serverError.value)
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-[420px] px-6 py-14 md:py-20">
    <div class="reveal flex items-center gap-2.5">
      <span class="w-2.5 h-2.5 bg-accent" />
      <span
        class="font-display text-[19px] font-semibold tracking-[-0.01em] leading-none"
        style="font-variation-settings: 'WONK' 1"
      >
        NOVAMALL
      </span>
    </div>

    <h1 class="reveal section-title mt-7">创建账号</h1>
    <p class="reveal mt-2 text-sm text-ink-3">注册后即可下单、领券、管理收货地址。</p>

    <form class="reveal mt-9 space-y-7" novalidate @submit.prevent="submit">
      <p
        v-if="serverError"
        class="bg-accent-soft text-accent text-sm px-3.5 py-2.5 rounded-[2px]"
        role="alert"
      >
        {{ serverError }}
      </p>

      <div>
        <label class="field-label" for="reg-username">用户名</label>
        <input
          id="reg-username"
          v-model="form.username"
          class="field"
          type="text"
          autocomplete="username"
          placeholder="3-50 位字母、数字、下划线"
          @blur="check('username')"
          @input="errors.username = ''"
        />
        <p v-if="errors.username" class="field-error">{{ errors.username }}</p>
      </div>

      <div>
        <label class="field-label" for="reg-email">邮箱</label>
        <input
          id="reg-email"
          v-model="form.email"
          class="field"
          type="email"
          autocomplete="email"
          placeholder="you@example.com"
          @blur="check('email')"
          @input="errors.email = ''"
        />
        <p v-if="errors.email" class="field-error">{{ errors.email }}</p>
      </div>

      <div>
        <label class="field-label" for="reg-password">密码</label>
        <div class="relative">
          <input
            id="reg-password"
            v-model="form.password"
            class="field pr-14"
            :type="showPassword ? 'text' : 'password'"
            autocomplete="new-password"
            placeholder="6-72 字节"
            @blur="check('password')"
            @input="check('password')"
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

        <!-- 强度条：三段式，颜色跟着强度变，弱的时候用强调色示警 -->
        <div v-if="form.password" class="mt-3 flex items-center gap-3">
          <div class="flex-1 flex gap-1">
            <span
              v-for="i in 3"
              :key="i"
              class="h-[3px] flex-1 transition-colors"
              :class="i <= strength ? strengthBarClass : 'bg-rule'"
            />
          </div>
          <span class="text-xs text-ink-3 w-6">{{ strengthLabel }}</span>
        </div>
      </div>

      <div>
        <label class="field-label" for="reg-confirm">确认密码</label>
        <input
          id="reg-confirm"
          v-model="form.confirm_password"
          class="field"
          :type="showPassword ? 'text' : 'password'"
          autocomplete="new-password"
          placeholder="请再次输入密码"
          @blur="check('confirm_password')"
          @input="errors.confirm_password = ''"
        />
        <p v-if="errors.confirm_password" class="field-error">{{ errors.confirm_password }}</p>
      </div>

      <div>
        <label class="field-label" for="reg-nickname">昵称（可选）</label>
        <input
          id="reg-nickname"
          v-model="form.nickname"
          class="field"
          type="text"
          placeholder="不填则默认使用用户名"
          @blur="check('nickname')"
          @input="errors.nickname = ''"
        />
        <p v-if="errors.nickname" class="field-error">{{ errors.nickname }}</p>
      </div>

      <button type="submit" class="btn btn-accent btn-lg btn-block" :disabled="submitting">
        {{ submitting ? '注册中…' : '注册' }}
      </button>
    </form>

    <p class="mt-6 text-sm text-ink-3">
      已有账号？
      <RouterLink to="/login" class="text-ink underline decoration-rule-strong hover:decoration-accent transition-colors">
        去登录
      </RouterLink>
    </p>
  </div>
</template>
