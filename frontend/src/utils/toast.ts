/* ============================================================
   轻量 Toast
   ------------------------------------------------------------
   没有引入 UI 库。整个前端只有这一个全局提示需求，
   为它装一个组件库不划算。

   用法：
     import { toast } from '@/utils/toast'
     toast.success('已加入购物车')
     toast.error(err.message)
   ============================================================ */

import { reactive } from 'vue'

export type ToastKind = 'success' | 'error' | 'info'

export interface ToastItem {
  id: number
  kind: ToastKind
  message: string
}

let seq = 0

export const toastState = reactive({
  items: [] as ToastItem[],
})

function push(kind: ToastKind, message: string, duration = 2600) {
  const id = ++seq
  toastState.items.push({ id, kind, message })

  // 同屏最多 4 条，多了挤在一起看不清
  if (toastState.items.length > 4) {
    toastState.items.shift()
  }

  setTimeout(() => dismiss(id), duration)
  return id
}

export function dismiss(id: number) {
  const i = toastState.items.findIndex((t) => t.id === id)
  if (i >= 0) toastState.items.splice(i, 1)
}

export const toast = {
  success: (msg: string) => push('success', msg),
  error: (msg: string) => push('error', msg, 3600),
  info: (msg: string) => push('info', msg),
  dismiss,
}
