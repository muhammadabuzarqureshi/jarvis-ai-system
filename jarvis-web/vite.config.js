import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Development only. The installed app uses server.mjs.
  server: {
    proxy: {
      '/api': { target: process.env.OLLAMA_URL || 'http://127.0.0.1:11434', changeOrigin: true },
    },
  },
})
