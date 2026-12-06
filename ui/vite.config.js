import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// The engine API (uv run uvicorn api.app:app --port 8000); override with VITE_API_TARGET in ui/.env.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
    plugins: [react()],
    server: { port: 5173, proxy: { '/api': { target: env.VITE_API_TARGET || 'http://localhost:8000', changeOrigin: true } } },
    preview: { port: 4173, proxy: { '/api': { target: env.VITE_API_TARGET || 'http://localhost:8000', changeOrigin: true } } },
  };
});
