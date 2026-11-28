import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// Served under /ads/ next to the web app (/app/) and website, so it shares the API origin and Caddy rules.
// The CSP's connect-src allows only this origin and the configured API origin.
export default defineConfig(({ mode }) => {
  const api = loadEnv(mode, process.cwd(), 'VITE_').VITE_API_URL || 'http://localhost:8787'
  const origin = new URL(api).origin
  return {
    base: '/ads/',
    plugins: [react(), { name: 'csp-api-origin', transformIndexHtml: (html: string) => html.replaceAll('%API_ORIGIN%', origin) }],
  }
})
