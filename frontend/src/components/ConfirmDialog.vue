<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    title?: string
    description?: string
    confirmText?: string
    cancelText?: string
    /** 危险操作（删除、取消订单）用红色确认按钮 */
    danger?: boolean
    loading?: boolean
  }>(),
  {
    title: '确认操作',
    description: '',
    confirmText: '确定',
    cancelText: '取消',
    danger: false,
    loading: false,
  },
)

const emit = defineEmits<{ confirm: []; cancel: [] }>()

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.open) emit('cancel')
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      window.addEventListener('keydown', onKeydown)
      document.body.style.overflow = 'hidden'
    } else {
      window.removeEventListener('keydown', onKeydown)
      document.body.style.overflow = ''
    }
  },
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="open"
        class="fixed inset-0 z-[110] flex items-center justify-center p-4 bg-ink/32 backdrop-blur-[2px]"
        @click.self="emit('cancel')"
      >
        <div
          class="w-full max-w-[400px] bg-paper border border-rule shadow-[0_20px_60px_-20px_rgba(26,23,20,0.5)]"
          role="dialog"
          aria-modal="true"
        >
          <div class="px-6 pt-6 pb-5">
            <h3 class="font-display text-lg font-semibold tracking-[-0.01em]">{{ title }}</h3>
            <p v-if="description" class="mt-2 text-sm text-ink-2 leading-relaxed">
              {{ description }}
            </p>
            <slot />
          </div>

          <div class="px-6 py-4 bg-paper-2 border-t border-rule flex justify-end gap-2">
            <button class="btn btn-ghost btn-sm" :disabled="loading" @click="emit('cancel')">
              {{ cancelText }}
            </button>
            <button
              class="btn btn-sm"
              :class="danger ? 'btn-accent' : 'btn-primary'"
              :disabled="loading"
              @click="emit('confirm')"
            >
              {{ loading ? '处理中…' : confirmText }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
