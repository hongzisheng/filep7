import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  // 同时读取项目根目录 .env 与 frontend/.env，VITE_API_TARGET 可覆盖开发代理目标
  const env = loadEnv(mode, fileURLToPath(new URL('..', import.meta.url)), '')
  const apiTarget = env.VITE_API_TARGET || 'http://127.0.0.1:5000'

  return {
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '127.0.0.1',
      port: 5173,
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
        },
      },
    },
    build: {
      outDir: 'dist',
      // 不整批清空 dist/assets，避免覆盖/删除大量历史构建产物；index.html 始终指向最新哈希资源
      emptyOutDir: false,
    },
  }
})
