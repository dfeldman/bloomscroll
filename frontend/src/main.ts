// FROZEN CONTRACT
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import '@fontsource-variable/inter'
import '@fontsource-variable/newsreader'
import '@fontsource-variable/literata'
import '@fontsource-variable/fraunces'
import '@fontsource-variable/jetbrains-mono'
import './styles/tokens.css'
import './styles/base.css'
import App from './App.vue'
import { router } from './router'
import { installTheme } from './theme'

const app = createApp(App)
app.use(createPinia())
app.use(router)
installTheme() // FE-THEME: watches session settings and applies CSS variables to <html>
app.mount('#app')
