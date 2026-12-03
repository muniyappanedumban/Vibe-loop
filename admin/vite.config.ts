import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { csp } from './csp.ts'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [react(), {
    name: 'csp', apply: 'build',   // the dev server needs inline scripts of its own
    transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: csp(loadEnv(mode, process.cwd(), 'VITE_').VITE_API_URL) }, injectTo: 'head-prepend' as const }],
  }],
}))
