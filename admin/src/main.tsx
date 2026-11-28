import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { API_URL } from './api'
import { initMotion } from './motion'

// ENT-2: report uncaught admin errors (scrubbed server-side) so they show in Admin → Vitals → Errors.
const report = (e: unknown) => { const err = e instanceof Error ? e : new Error(String(e));
  fetch(`${API_URL}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ source: 'admin', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route: location.hash.slice(0, 200), platform: 'web' }) }).catch(() => {}) }
window.addEventListener('error', ev => report(ev.error ?? ev.message))
window.addEventListener('unhandledrejection', ev => report(ev.reason))

initMotion()  // Motion & Graphics: admin places follow the same switches as the app
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
