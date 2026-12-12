import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import SharedMarkdown from './components/SharedMarkdown.vue'
import router from './router'
import './assets/main.css'

const app = createApp(App)

app.component('SharedMarkdown', SharedMarkdown)
app.use(createPinia())
app.use(router)
app.mount('#app')
