<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string
    description?: string
    /** 空状态的大字符，默认用一个句点 */
    glyph?: string
    actionText?: string
  }>(),
  { title: '这里还没有内容', description: '', glyph: '·', actionText: '' },
)

defineEmits<{ action: [] }>()
</script>

<template>
  <div class="py-20 flex flex-col items-center text-center">
    <div
      class="font-display text-6xl text-ink-4/60 mb-4 leading-none select-none"
      style="font-variation-settings: 'WONK' 1"
    >
      {{ glyph }}
    </div>
    <p class="text-sm text-ink-2">{{ title }}</p>
    <p v-if="description" class="mt-1.5 text-xs text-ink-3 max-w-sm leading-relaxed">
      {{ description }}
    </p>
    <button v-if="actionText" class="btn btn-outline btn-sm mt-5" @click="$emit('action')">
      {{ actionText }}
    </button>
    <slot />
  </div>
</template>
