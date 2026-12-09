<script setup lang="ts">
/**
 * mock 模式提示条。
 *
 * 用一条明确的横幅告诉用户"你看到的是假数据"，
 * 而不是让他自己困惑"为什么下完单数据库里没有"。
 */
import { ref } from 'vue'

const visible = ref(true)
</script>

<template>
  <Transition name="fade">
    <div
      v-if="visible"
      class="bg-ink text-paper/90 text-xs"
      role="status"
    >
      <div class="mx-auto max-w-[1320px] px-6 py-1.5 flex items-start justify-between gap-4">
        <span class="flex items-start gap-2 min-w-0 leading-relaxed">
          <span class="live-dot mt-1.5 shrink-0" />
          <span>
            当前为 <strong class="text-paper font-medium">Mock 模式</strong> —— 数据全部来自前端本地，不会请求后端。
            后端写好后改
            <code class="font-mono text-[11px] bg-white/10 px-1 py-0.5">frontend/.env.development.local</code>
            里的 <code class="font-mono text-[11px] bg-white/10 px-1 py-0.5">VITE_USE_MOCK=false</code> 即可切换
            （也可以直接改 <code class="font-mono text-[11px] bg-white/10 px-1 py-0.5">.env.development</code>）。
          </span>
        </span>
        <button
          class="text-paper/50 hover:text-paper transition-colors shrink-0 text-base leading-none mt-0.5"
          aria-label="关闭提示"
          @click="visible = false"
        >
          ×
        </button>
      </div>
    </div>
  </Transition>
</template>
