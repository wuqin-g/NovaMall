import { createApp } from 'vue'
import { createPinia } from 'pinia'

// 字体走本地 npm 包而不是 Google Fonts CDN。
// 国内直连 Google Fonts 基本加载不出来，本地打包反而更快也更稳。
import '@fontsource-variable/fraunces'
import '@fontsource-variable/archivo'

import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
