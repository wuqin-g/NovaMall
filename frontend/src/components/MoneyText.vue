<script setup lang="ts">
/** 价格展示。全站价格都走这个组件，保证格式一致、数字等宽 */
import { computed } from 'vue'
import { formatMoney } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    value: string | number | null | undefined
    /** 划线价样式 */
    strike?: boolean
    size?: 'sm' | 'md' | 'lg' | 'xl'
    accent?: boolean
  }>(),
  { strike: false, size: 'md', accent: false },
)

const text = computed(() => formatMoney(props.value))

const sizeClass = computed(
  () =>
    ({
      sm: 'text-sm',
      md: 'text-base',
      lg: 'price--lg',
      xl: 'price--xl',
    })[props.size],
)
</script>

<template>
  <span v-if="strike" class="price--strike tnum">¥{{ text }}</span>
  <span
    v-else
    class="price tnum"
    :class="[sizeClass, accent && 'price--accent']"
  >
    <span class="cny">¥</span><span>{{ text }}</span>
  </span>
</template>
