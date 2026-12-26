import { startPlainNames } from './plainNames';
import { API_URL } from './api';
import { StrictMode } from 'react';
import { StepUpSheet } from './StepUp';
import { createRoot } from 'react-dom/client';
import './fonts/fonts.css';
import './index.css';
import './motion/motions.css';
import './effects.css';   // effects engine: keyframes only; nothing moves until admin turns it on
import App from './App';

// One page-open for the admin's totals: site name and path only, no cookie or id; counted only while the "Website visit counter" switch is on.
fetch(API_URL + '/public/site/visit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ site: 'ads', page: '/' }), credentials: 'omit', keepalive: true }).catch(() => {});
createRoot(document.getElementById('root')!).render(<StrictMode><App /><StepUpSheet /></StrictMode>);

void startPlainNames(API_URL);
