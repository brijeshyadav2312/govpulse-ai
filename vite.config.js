import { defineConfig } from 'vite'

const proxy = {
  '/api': {
    target: 'http://127.0.0.1:8000',
    changeOrigin: false,
  },
}

export default defineConfig({
  root: 'web',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  server: {
    host: true,
    port: 3000,
    strictPort: false,
    allowedHosts: true,
    proxy,
  },
  preview: {
    host: true,
    port: 3000,
    strictPort: false,
    allowedHosts: true,
    proxy,
  },
})
