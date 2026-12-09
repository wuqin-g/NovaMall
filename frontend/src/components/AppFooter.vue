<script setup lang="ts">
const year = new Date().getFullYear()

const columns = [
  {
    title: '购物指南',
    links: ['购物流程', '会员介绍', '常见问题', '联系客服'],
  },
  {
    title: '配送方式',
    links: ['上门自提', '211 限时达', '配送服务查询', '配送费收取标准'],
  },
  {
    title: '支付方式',
    links: ['货到付款', '在线支付', '分期付款', '公司转账'],
  },
  {
    title: '售后服务',
    links: ['售后政策', '价格保护', '退款说明', '返修/退换货'],
  },
]
</script>

<template>
  <footer class="mt-24 bg-night text-paper/75">
    <div class="mx-auto max-w-[1320px] px-6 py-14">
      <div class="grid grid-cols-2 md:grid-cols-5 gap-8">
        <div class="col-span-2 md:col-span-1">
          <div class="flex items-center gap-2.5 mb-3">
            <span class="w-2.5 h-2.5 bg-accent" />
            <span
              class="font-display text-[17px] font-semibold text-paper tracking-[-0.01em]"
              style="font-variation-settings: 'WONK' 1"
            >
              NOVAMALL
            </span>
          </div>
          <p class="text-xs leading-relaxed text-paper/50 max-w-[220px]">
            一个用于练习 FastAPI 全栈开发的示例商城。数据仅供演示。
          </p>
        </div>

        <div v-for="col in columns" :key="col.title">
          <h4 class="eyebrow !text-paper/45 mb-4">{{ col.title }}</h4>
          <ul class="space-y-2.5">
            <li v-for="link in col.links" :key="link">
              <span class="text-xs text-paper/60 hover:text-paper transition-colors cursor-default">
                {{ link }}
              </span>
            </li>
          </ul>
        </div>
      </div>

      <hr class="my-10 border-paper/10" />

      <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-[11px] text-paper/40">
        <span>© {{ year }} NovaMall · 星云商城 — 教学演示项目，非真实商业网站</span>
        <span class="font-mono">FastAPI · MySQL · Redis · SQLAlchemy · Vue 3</span>
      </div>
    </div>
  </footer>
</template>
