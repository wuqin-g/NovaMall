import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],

  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },

  server: {
    port: 5173,
    // 端口被占用时直接报错而不是自动换端口。
    // 因为后端的 CORS_ORIGINS 白名单里写死了 5173，自动换到 5174 会突然报跨域错误，
    // 那种"昨天还好好的"的问题很难查。宁可起不来，让你去杀掉占用端口的进程。
    strictPort: true,

    // ---------------------------------------------------------------
    // API 代理配置（默认【关闭】）
    //
    // 前端默认直连 http://localhost:8000，走真实的跨域请求。
    // 这是刻意的 —— CORS 是前后端分离绕不开的一课，你需要在
    // 后端的 CORSMiddleware 里配好 allow_origins。
    //
    // 如果 CORS 卡住了想先绕过去，把下面这段注释打开，
    // 同时把 .env.development 里的 VITE_API_BASE_URL 改成 /api/v1。
    // 原理：浏览器请求同源的 localhost:5173/api，由 Vite 开发服务器
    // 转发到 localhost:8000，浏览器感知不到跨域。
    //
    // ⚠️ 但代理只在开发环境有效。生产构建后没有 Vite 服务器做转发，
    //    那时还是得靠后端 CORS 或 nginx 同域部署。所以别把代理当解法。
    // ---------------------------------------------------------------
    proxy: {
      '/uploads': 'http://localhost:8000',
      // '/api': {
      //   target: 'http://localhost:8000',
      //   changeOrigin: true,
      // },
    },
  },

  build: {
    // 生产构建不生成 sourcemap，体积更小
    sourcemap: false,
    chunkSizeWarningLimit: 800,
  },
})
