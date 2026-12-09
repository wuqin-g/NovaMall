<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    page: number
    size: number
    total: number
    /** 最多显示几个页码按钮 */
    maxButtons?: number
  }>(),
  { maxButtons: 7 },
)

const emit = defineEmits<{ change: [page: number] }>()

const pages = computed(() => (props.total > 0 ? Math.ceil(props.total / props.size) : 0))

/** 页码窗口：总页数多时只显示当前页附近的，两端用省略号 */
const visible = computed<Array<number | '...'>>(() => {
  const total = pages.value
  const cur = props.page
  const max = props.maxButtons

  if (total <= max) return Array.from({ length: total }, (_, i) => i + 1)

  const half = Math.floor((max - 2) / 2)
  let start = Math.max(2, cur - half)
  let end = Math.min(total - 1, cur + half)

  // 靠近两端时把窗口拉回来，保持按钮数量稳定
  if (cur - half <= 2) end = Math.min(total - 1, max - 2)
  if (cur + half >= total - 1) start = Math.max(2, total - (max - 3))

  const out: Array<number | '...'> = [1]
  if (start > 2) out.push('...')
  for (let i = start; i <= end; i++) out.push(i)
  if (end < total - 1) out.push('...')
  out.push(total)
  return out
})

function go(p: number) {
  if (p < 1 || p > pages.value || p === props.page) return
  emit('change', p)
}
</script>

<template>
  <nav v-if="pages > 0" class="flex items-center justify-center gap-1" aria-label="分页">
    <button
      class="w-9 h-9 flex items-center justify-center text-sm text-ink-2 hover:text-ink hover:bg-paper-2 transition-colors disabled:opacity-30 disabled:hover:bg-transparent"
      :disabled="page <= 1"
      aria-label="上一页"
      @click="go(page - 1)"
    >
      ‹
    </button>

    <template v-for="(item, i) in visible" :key="`${item}-${i}`">
      <span v-if="item === '...'" class="w-9 h-9 flex items-center justify-center text-ink-4 text-sm select-none">
        …
      </span>
      <button
        v-else
        class="w-9 h-9 flex items-center justify-center text-sm tnum transition-colors"
        :class="
          item === page
            ? 'bg-ink text-paper'
            : 'text-ink-2 hover:text-ink hover:bg-paper-2'
        "
        :aria-current="item === page ? 'page' : undefined"
        @click="go(item)"
      >
        {{ item }}
      </button>
    </template>

    <button
      class="w-9 h-9 flex items-center justify-center text-sm text-ink-2 hover:text-ink hover:bg-paper-2 transition-colors disabled:opacity-30 disabled:hover:bg-transparent"
      :disabled="page >= pages"
      aria-label="下一页"
      @click="go(page + 1)"
    >
      ›
    </button>
  </nav>
</template>
