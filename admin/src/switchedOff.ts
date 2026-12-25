/* Which switch closed an answer (owner 24 Dec: "I want to turn it on here itself"). The server names it in X-Switch-Off; api.ts notes it here,
   and the place that could not load shows that switch (TurnOn.tsx). Forgotten when another page is opened. */
import { useSyncExternalStore } from 'react';

let closed: Record<string, string> = {};      // path without its question part -> switch key
let asked: Record<string, string> = {};      // the same path as it was asked
let shownHere: Record<string, number> = {};      // switches that already have their own button on the page
let state = { closed, shownHere };
const heard = new Set<() => void>();
const tell = () => { state = { closed, shownHere }; heard.forEach(f => f()); };
const bare = (path: string) => path.split('?')[0];

export const noteClosed = (path: string, key: string) => { if (closed[bare(path)] !== key) { closed = { ...closed, [bare(path)]: key }; tell(); } asked[bare(path)] = path; };
export const noteOpen = (path: string) => { if (bare(path) in closed) { const { [bare(path)]: _gone, ...rest } = closed; closed = rest; tell(); } };
export const forgetClosed = () => { closed = {}; asked = {}; tell(); };
/** What this switch closed on the open page, as it was asked. */
export const pathsOf = (key: string) => Object.keys(closed).filter(p => closed[p] === key).map(p => asked[p] ?? p);
export const claim = (key: string) => { shownHere = { ...shownHere, [key]: (shownHere[key] ?? 0) + 1 }; tell(); return () => { shownHere = { ...shownHere, [key]: shownHere[key] - 1 }; tell(); }; };
/** The switches that closed something on this page and have no button there yet. */
export const leftOver = (s: { closed: Record<string, string>; shownHere: Record<string, number> }) => [...new Set(Object.values(s.closed))].filter(k => !(s.shownHere[k] > 0)).sort();
export const useClosed = () => useSyncExternalStore(f => { heard.add(f); return () => { heard.delete(f); }; }, () => state);
if (typeof addEventListener === 'function') { let page = ''; addEventListener('hashchange', () => { const p = location.hash.split('?')[0]; if (p !== page) { page = p; forgetClosed(); } }); }
