<script setup lang="ts">
/**
 * 骨架屏。加载中用轮廓而不是转圈 —— 转圈会让人盯着空白等，
 * 骨架屏让人提前看到布局，感知上更快。
 */
withDefaults(
  defineProps<{
    /** 商品网格用 card，表格用 row，纯文本块用 text */
    variant?: 'card' | 'row' | 'text'
    count?: number
  }>(),
  { variant: 'text', count: 3 },
)

const rows = (n: number) => Array.from({ length: n }, (_, i) => i)
</script>

<template>
  <div v-if="variant === 'card'" class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-x-5 gap-y-8">
    <div v-for="i in rows(count)" :key="i">
      <div class="skeleton aspect-square" />
      <div class="skeleton h-3.5 mt-3 w-4/5" />
      <div class="skeleton h-3 mt-2 w-1/3" />
    </div>
  </div>

  <div v-else-if="variant === 'row'" class="space-y-0">
    <div v-for="i in rows(count)" :key="i" class="flex items-center gap-4 py-4 border-b border-rule">
      <div class="skeleton w-16 h-16 shrink-0" />
      <div class="flex-1 space-y-2">
        <div class="skeleton h-3.5 w-2/5" />
        <div class="skeleton h-3 w-1/4" />
      </div>
      <div class="skeleton h-3 w-16" />
    </div>
  </div>

  <div v-else class="space-y-2.5">
    <div v-for="i in rows(count)" :key="i" class="skeleton h-3.5" :style="{ width: `${90 - i * 12}%` }" />
  </div>
</template>
