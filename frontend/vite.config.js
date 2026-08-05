import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    watch: {
      // Docker Desktop on Windows doesn't propagate native filesystem events
      // from bind mounts into the Linux container, so Vite's default watcher
      // never sees edits — poll instead.
      usePolling: true,
      interval: 300,
    },
  },
})
