import { startPlainNames } from './plainNames';
import { API_URL } from './api';
import { StrictMode } from 'react';
import { StepUpSheet } from './StepUp';
import { createRoot } from 'react-dom/client';
import './fonts/fonts.css';
import './index.css';
import './newlook.css';
import './motion/motions.css';
import './effects.css';   // effects engine: keyframes only; nothing moves until admin turns it on
import App from './App';
import { PageGuard } from './PageGuard';

// One page-open for the admin's totals: site name and path only, no cookie or id; counted only while the "Website visit counter" switch is on.
fetch(API_URL + '/public/site/visit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ site: 'ads', page: '/' }), credentials: 'omit', keepalive: true }).catch(() => {});
// A fault of this website reaches the team's error desk (Admin, Vitals): the fault, its place in the code and the page's name; nothing about the person. Five a visit at most.
let tells = 5; const tell = (e: unknown) => { if (tells-- <= 0) return; const err = e instanceof Error ? e : new Error(String(e));
  fetch(API_URL + '/client-errors', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source: 'web', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route: location.hash.split('?')[0].slice(0, 200), platform: 'web' }) }).catch(() => {}); };
window.addEventListener('error', ev => { if (ev.error) tell(ev.error); }); window.addEventListener('unhandledrejection', ev => tell(ev.reason));
createRoot(document.getElementById('root')!).render(<StrictMode><PageGuard><App /><StepUpSheet /></PageGuard></StrictMode>);

void startPlainNames(API_URL);
