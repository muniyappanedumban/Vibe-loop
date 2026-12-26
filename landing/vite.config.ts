/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Dev-only proxy: browsers can't call the LoopVib API from localhost because the API's CORS list
// (correctly) doesn't include it. Set VITE_API_BASE_URL=/api and DEV_API_PROXY_TARGET=<api origin> in .env.local.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.DEV_API_PROXY_TARGET;
  return {
    plugins: [react()],
    server: target ? { proxy: { '/api': { target, changeOrigin: true, rewrite: p => p.replace(/^\/api/, '') } } } : {},
    preview: target ? { proxy: { '/api': { target, changeOrigin: true, rewrite: p => p.replace(/^\/api/, '') } } } : {},
    build: { target: 'es2022', sourcemap: false },
    test: { environment: 'jsdom', globals: true, setupFiles: ['tests/unit/setup.ts'], include: ['tests/unit/**/*.test.{ts,tsx}'], testTimeout: 20_000 },
  };
});
