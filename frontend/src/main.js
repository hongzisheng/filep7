import { createApp } from 'vue'
import '@fontsource/bungee/400.css'
import '@fontsource/titan-one/400.css'
import '@fontsource/zcool-kuaile/400.css'
import '@fontsource/press-start-2p/400.css'
import './styles/main.css'
import './styles/feature.css'
import './styles/cosmetics.css'
import './styles/table-themes.css'
import App from './App.vue'
import router from './router'
import { initSession } from './store'

await initSession()

createApp(App).use(router).mount('#app')
