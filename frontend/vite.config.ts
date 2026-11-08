/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

import { defineConfig } from 'vite'

// Extra hosts for the dev server (e.g. a tunnel domain), comma-separated, from .env.
const allowedHosts = (process.env.FRONTEND_ALLOWED_HOSTS ?? '')
  .split(',')
  .map((host) => host.trim())
  .filter(Boolean)

// Backend address as seen from the frontend container; the browser never calls it directly.
const backendTarget = process.env.BACKEND_PROXY_TARGET ?? 'http://localhost:8080'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    allowedHosts,
    proxy: {
      '/api': { target: backendTarget, changeOrigin: true },
      '/healthz': { target: backendTarget, changeOrigin: true },
    },
    // Bind mounts from the Windows filesystem do not deliver inotify events.
    watch: { usePolling: true },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
  },
})
