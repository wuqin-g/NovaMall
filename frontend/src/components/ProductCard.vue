<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import AppImage from './AppImage.vue'
import MoneyText from './MoneyText.vue'
import type { Product } from '@/types'

const props = withDefaults(
  defineProps<{
    product: Product
    /** 列表中的序号，用于错开入场动画 */
    index?: number
  }>(),
  { index: 0 },
)

/** 折扣力度：省了百分比。没有划线价或没便宜时不显示 */
const savePercent = computed(() => {
  const p = Number(props.product.price)
  const o = Number(props.product.original_price ?? 0)
  if (!o || o <= p) return null
  return Math.round((1 - p / o) * 100)
})

const soldOut = computed(() => props.product.stock <= 0)
const lowStock = computed(() => props.product.stock > 0 && props.product.stock <= 10)

/** 错开动画：每张卡延迟 40ms，超过 8 张就不再累加，避免等待太久 */
const revealDelay = computed(() => `${Math.min(props.index, 8) * 40}ms`)
</script>

<template>
  <RouterLink
    :to="`/products/${product.id}`"
    class="group block reveal"
    :style="{ animationDelay: revealDelay }"
  >
    <div class="relative overflow-hidden bg-paper-2">
      <AppImage
        :src="product.main_image"
        :alt="product.name"
        :seed="product.name"
        class="transition-transform duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.035]"
      />

      <!-- 折扣角标 -->
      <span
        v-if="savePercent"
        class="absolute top-3 left-3 tag tag-accent tnum"
      >
        -{{ savePercent }}%
      </span>

      <!-- 售罄遮罩 -->
      <div
        v-if="soldOut"
        class="absolute inset-0 bg-paper/72 flex items-center justify-center"
      >
        <span class="eyebrow !text-ink-2 border border-ink-2 px-3 py-1">已售罄</span>
      </div>
    </div>

    <div class="pt-3">
      <h3
        class="text-[13.5px] leading-snug text-ink line-clamp-2 min-h-[2.6em] group-hover:text-accent transition-colors duration-200"
      >
        {{ product.name }}
      </h3>

      <p v-if="product.subtitle" class="mt-1 text-[11.5px] text-ink-3 line-clamp-1">
        {{ product.subtitle }}
      </p>

      <div class="mt-2.5 flex items-baseline gap-2 flex-wrap">
        <MoneyText :value="product.price" accent />
        <MoneyText v-if="product.original_price" :value="product.original_price" strike />
      </div>

      <div class="mt-2 flex items-center justify-between text-[11px] text-ink-3 tnum">
        <span>已售 {{ product.sales }}</span>
        <span v-if="lowStock" class="text-accent">仅剩 {{ product.stock }} 件</span>
      </div>
    </div>
  </RouterLink>
</template>
