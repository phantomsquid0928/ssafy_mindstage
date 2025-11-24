import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    // 개발 서버 설정
    port: 5173,
    proxy: {
      // API 프록시 설정
      '/api': {
        target: 'https://mindstage.duckdns.org',
        changeOrigin: true,
        secure: false, 
      }
    }
  }
})

