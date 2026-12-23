import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server proxies /api to the FastAPI service (uvicorn stellix.api.main:app --port 8000).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true, // never silently move to another port (duplicate dev servers)
    proxy: { '/api': `http://127.0.0.1:${process.env.STELLIX_API_PORT ?? 8000}` },
  },
})
