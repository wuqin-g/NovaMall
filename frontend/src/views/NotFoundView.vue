<script setup lang="ts">
/**
 * 404。
 *
 * 不做插画、不做外太空——那类页面信息量为零，只是把用户逗笑。
 * 这里只给一个衬线大数字、一句人话、两条出口。
 */
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<template>
  <div class="mx-auto max-w-[560px] px-6 py-24 md:py-36 text-center">
    <p
      class="font-display text-[88px] md:text-[128px] leading-none font-semibold text-ink tracking-[-0.04em] select-none"
      style="font-variation-settings: 'WONK' 1"
    >
      404
    </p>

    <div class="mx-auto mt-6 h-px w-16 bg-accent" />

    <h1 class="mt-6 font-display text-2xl font-semibold tracking-[-0.01em]">
      这里没有你要找的页面
    </h1>
    <p class="mt-3 text-sm text-ink-3 leading-relaxed">
      链接可能已经失效，或者地址输错了一个字符。不如从首页重新开始。
    </p>

    <div class="mt-9 flex items-center justify-center gap-3 flex-wrap">
      <button class="btn btn-accent" @click="router.push({ name: 'home' })">回到首页</button>
      <button class="btn btn-outline" @click="router.push({ name: 'products' })">去逛商品</button>
    </div>
  </div>
</template>
