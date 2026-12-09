<script setup lang="ts">
/**
 * 商品/头像图片，带优雅降级。
 *
 * 为什么需要它：
 * 种子数据里的图片用的是 picsum.photos，这是个需要联网的占位图服务。
 * 国内访问不稳定，断网时更是一片空白 —— 那会让整个页面看起来很糟。
 *
 * 这个组件在加载失败时，会用商品名生成一张确定性的 SVG 占位图：
 * 色相由字符串哈希决定（所以同一个商品每次颜色一样），
 * 上面印商品首字。看起来像是刻意设计的，而不是"图挂了"。
 */
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    src?: string | null
    alt?: string
    /** 传给 SVG 占位图做种子，通常用商品名 */
    seed?: string
    /** 占位图上的字，默认取 seed 首字 */
    label?: string
    aspect?: string
  }>(),
  { src: null, alt: '', seed: '', label: '', aspect: 'square' },
)

const failed = ref(false)

watch(
  () => props.src,
  () => {
    failed.value = false
  },
)

const showFallback = computed(() => !props.src || failed.value)

/** 字符串 → 稳定的色相，保证同一商品每次都是同一个颜色 */
function hueOf(str: string): number {
  let h = 0
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 360
  return h
}

const fallbackStyle = computed(() => {
  const h = hueOf(props.seed || props.alt || 'novamall')
  // 低饱和度 + 高亮度，和整体暖纸色调性一致，不会跳出来抢视线
  return {
    background: `linear-gradient(135deg,
      hsl(${h} 22% 88%) 0%,
      hsl(${(h + 24) % 360} 18% 81%) 100%)`,
  }
})

const fallbackLabel = computed(() => {
  const text = props.label || props.seed || props.alt || ''
  return text.trim().slice(0, 1) || '·'
})

const aspectClass = computed(() =>
  props.aspect === 'square' ? 'aspect-square' : props.aspect === 'wide' ? 'aspect-[4/3]' : '',
)
</script>

<template>
  <div class="relative overflow-hidden bg-paper-2" :class="aspectClass">
    <img
      v-if="!showFallback"
      :src="src!"
      :alt="alt"
      loading="lazy"
      class="w-full h-full object-cover"
      @error="failed = true"
    />

    <div
      v-else
      class="w-full h-full flex items-center justify-center select-none"
      :style="fallbackStyle"
      :aria-label="alt"
      role="img"
    >
      <span
        class="font-display text-4xl text-ink/25"
        style="font-variation-settings: 'WONK' 1"
      >
        {{ fallbackLabel }}
      </span>
    </div>
  </div>
</template>
