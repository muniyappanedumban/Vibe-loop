import { startPlainNames } from './lib/plainNames';
import { config } from './config';
import { StrictMode } from 'react';
import { createRoot, hydrateRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { AppRoutes } from './App';
import { watchErrors } from './lib/errors';
import './fonts/fonts.css';
import './styles/tokens.css';
import './styles/global.css';

const el = document.getElementById('root')!;
const app = <StrictMode><BrowserRouter><AppRoutes /></BrowserRouter></StrictMode>;
// Pages are prerendered to static HTML at build time; hydrate when that markup is present (dev server renders fresh).
if (el.firstElementChild) hydrateRoot(el, app); else createRoot(el).render(app);

// after hydration, so the prerendered page and the first render agree
if (config.apiBaseUrl) watchErrors(config.apiBaseUrl);
if (config.apiBaseUrl) setTimeout(() => { void startPlainNames(config.apiBaseUrl); }, 0);
