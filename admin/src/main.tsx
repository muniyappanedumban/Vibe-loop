import { startPlainNames } from './plainNames'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './fonts/fonts.css'
import './index.css'
import './looks.css'
import './newlook.css'
import App from './App.tsx'
import { PageGuard } from './PageGuard'
import { API_URL } from './api'

// ENT-2: report uncaught admin errors (scrubbed server-side) so they show in Admin → Vitals → Errors.
const report = (e: unknown) => { const err = e instanceof Error ? e : new Error(String(e));
  fetch(`${API_URL}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ source: 'admin', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route: location.hash.slice(0, 200), platform: 'web' }) }).catch(() => {}) }
window.addEventListener('error', ev => report(ev.error ?? ev.message))
window.addEventListener('unhandledrejection', ev => report(ev.reason))

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PageGuard><App /></PageGuard>
  </StrictMode>,
)

// The same server switch turns on the Skyline look of this panel (index.css, :root[data-skyline]); off or offline keeps the earlier look.
void startPlainNames(API_URL).then(on => { if (on) document.documentElement.dataset.skyline = '1' })
// 19 Dec compact look (features.lookCompact, OFF): smaller admin cards; nothing changes while the switch is off or the server can't be reached.
void fetch(`${API_URL}/app-config`).then(r => (r.ok ? r.json() : null)).then(c => { if (c?.features?.lookCompact === true) document.documentElement.dataset.compact = '1' }).catch(() => {})
