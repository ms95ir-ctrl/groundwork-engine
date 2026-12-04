import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Switch fake -> real API: change VITE_API_TARGET in ui/.env (one line).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
    plugins: [react()],
    server: { port: 5173, proxy: { '/api': { target: env.VITE_API_TARGET || 'http://localhost:8787', changeOrigin: true } } },
    preview: { port: 4173, proxy: { '/api': { target: env.VITE_API_TARGET || 'http://localhost:8787', changeOrigin: true } } },
  };
});
