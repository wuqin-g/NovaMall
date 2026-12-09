<script setup lang="ts">
import type { StatusStyle } from '@/utils/format'

withDefaults(
  defineProps<{
    status?: StatusStyle
    /** 直接给文案时不用传 status */
    label?: string
    tone?: StatusStyle['tone']
  }>(),
  { status: undefined, label: '', tone: 'muted' },
)
</script>

<template>
  <span class="tag" :class="`tag-${status?.tone ?? tone}`">
    {{ status?.label ?? label }}
  </span>
</template>
