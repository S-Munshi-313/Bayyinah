import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  base: '/workspace/',
  build: {
    rollupOptions: {
      output: { manualChunks: { canvas: ['@xyflow/react'] } },
    },
  },
  plugins: [react(), tailwindcss()],
})
