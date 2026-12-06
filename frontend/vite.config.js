import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const DJANGO = 'http://127.0.0.1:8000'

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // In production Django serves the built files from STATIC_URL (/static/).
  base: command === 'build' ? '/static/' : '/',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    // In development the browser only talks to Vite (localhost:5173), and Vite
    // forwards API/admin/media calls to Django. To the browser it is all one
    // origin, so session cookies and CSRF work exactly as in production and no
    // CORS configuration is needed.
    proxy: {
      '/api': DJANGO,
      '/admin': DJANGO,
      '/media': DJANGO,
    },
  },
}))
