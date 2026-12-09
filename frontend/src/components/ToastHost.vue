<script setup lang="ts">
import { toastState, dismiss } from '@/utils/toast'

const toneClass: Record<string, string> = {
  success: 'border-l-success',
  error: 'border-l-accent',
  info: 'border-l-info',
}
</script>

<template>
  <div class="fixed bottom-6 right-6 z-[100] flex flex-col gap-2 pointer-events-none">
    <TransitionGroup
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="opacity-0 translate-x-4"
      leave-active-class="transition duration-150 ease-in absolute"
      leave-to-class="opacity-0"
    >
      <div
        v-for="item in toastState.items"
        :key="item.id"
        class="pointer-events-auto min-w-[240px] max-w-[380px] bg-ink text-paper border-l-2 pl-4 pr-3 py-3 text-sm flex items-start gap-3 shadow-[0_10px_30px_-12px_rgba(26,23,20,0.5)]"
        :class="toneClass[item.kind]"
        role="status"
      >
        <span class="flex-1 leading-snug">{{ item.message }}</span>
        <button
          class="text-paper/40 hover:text-paper transition-colors text-base leading-none shrink-0 mt-0.5"
          aria-label="关闭"
          @click="dismiss(item.id)"
        >
          ×
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
