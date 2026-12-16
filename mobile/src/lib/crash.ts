// Crash reporting (ENT-2): uncaught JS errors and unhandled promise rejections go to POST /client-errors on the
// signed-in server (scrubbed there; no auth needed, rate-limited per IP). In development React Native's red box is unchanged;
// in a release build one stray error no longer closes the app (lib/stayOpen.ts). Imported once from index.ts, before the app loads.
import { AppState, Platform } from 'react-native';
import nacl from 'tweetnacl';
import './installRandom';
import { useSession, APP_VERSION } from './api';
import { stayOpen, exitLine } from './stayOpen';

// EM-25-028 crash-free sessions: a session is one app start, or a return after 30 min in the background. It is reported
// once with a random id (no user data); a fatal crash report carries the same id so the server can count crashed sessions.
let sessionId = '';
let lastActive = 0;
const SESSION_GAP_MS = 30 * 60_000;
function newId() {   // secure random through tweetnacl: a phone's engine has no globalThis.crypto
  const b = nacl.randomBytes(8);
  return 's' + Array.from(b, x => x.toString(36).padStart(2, '0')).join('').slice(0, 10) + Date.now().toString(36);
}
export function startSession() {
  const { apiUrl } = useSession.getState(); if (!apiUrl) return;
  sessionId = newId(); lastActive = Date.now();
  fetch(`${apiUrl}/client-sessions`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ sessionId, appVersion: APP_VERSION, platform: `${Platform.OS} ${Platform.Version ?? ''}`.trim() }) }).then(r => r.text()).catch(() => {});   // read the answer: an unread one can stay open
}
export function onAppState(state: string) {
  if (state === 'active') { if (!sessionId || Date.now() - lastActive > SESSION_GAP_MS) startSession(); lastActive = Date.now(); }
  else lastActive = Date.now();
}

let sending = 0;
export function report(e: unknown, fatal = false, route?: string) {
  if (sending > 5) return;                                      // never loop on a crash inside the reporter
  const err = e instanceof Error ? e : new Error(String(e));
  const { apiUrl } = useSession.getState(); if (!apiUrl) return;
  sending++;
  fetch(`${apiUrl}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ source: 'mobile', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route,
      appVersion: APP_VERSION, platform: `${Platform.OS} ${Platform.Version ?? ''}`.trim(), fatal, ...(fatal && sessionId ? { sessionId } : {}) }) })
    .then(r => r.text()).catch(() => {}).finally(() => { sending--; });
}

const EU = (globalThis as any).ErrorUtils;
if (EU?.getGlobalHandler) {
  const prev = EU.getGlobalHandler(); const startedAt = Date.now(); let earlier: number[] = [];
  EU.setGlobalHandler((e: unknown, isFatal?: boolean) => {
    const now = Date.now(), dev = typeof __DEV__ !== 'undefined' && __DEV__;
    const stay = !!isFatal && !dev && stayOpen(now, startedAt, earlier); earlier = [...earlier, now].slice(-10);
    try { report(e, !!isFatal && !stay); } catch {}
    if (!stay) prev?.(e, isFatal);
  });
}
/** A browser says this when a video is paused or leaves the page before it started, as in a quick swipe. Nothing is wrong. */
const playStopped = (e: any) => e?.name === 'AbortError' && /^The play\(\) request was interrupted/.test(e?.message ?? '');
const g = globalThis as any;
if (typeof g.addEventListener === 'function') {               // web build
  g.addEventListener('error', (ev: any) => report(ev?.error ?? ev?.message));
  g.addEventListener('unhandledrejection', (ev: any) => { if (!playStopped(ev?.reason)) report(ev?.reason); });
}

// Why the app closed last time, when Android says it was not the person (plugins/lastExit writes the file; older builds have none).
// The file goes only after the server has it: a phone without internet, or an app that closes again at once, tells it next time.
let telling = false;
export async function tellLastExit() {
  const { apiUrl } = useSession.getState(); if (Platform.OS !== 'android' || !apiUrl || telling) return;
  telling = true;
  try {
    const { File, Paths } = process.env.EXPO_OS === 'web' ? {} as any : require('expo-file-system'); const f = new File(Paths.document, 'vl-last-exit.json'); if (!f.exists) return;
    let phone = ''; try { const D = process.env.EXPO_OS === 'web' ? {} as any : require('expo-device'); phone = [D.brand, D.modelName].filter(Boolean).join(' '); } catch {}      // the make and model only, never the name a person gave the phone
    let x = null; try { x = exitLine(JSON.parse(f.textSync()), phone); } catch {}
    if (!x) { f.delete(); return; }
    const r = await fetch(`${apiUrl}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ source: 'mobile', message: `LastExit: ${x.message}`, stack: x.stack, appVersion: APP_VERSION, platform: `${Platform.OS} ${Platform.Version ?? ''}`.trim(), fatal: true, ...(sessionId ? { sessionId } : {}) }) });
    await r.text(); if (r.ok || r.status === 422) f.delete();
  } catch {} finally { telling = false; }
}
for (const ms of [1200, 15_000]) setTimeout(tellLastExit, ms);      // early: an app that closes in its first seconds never reached a later one

// Count the first session once the app module loads, and later ones on return from the background.
setTimeout(startSession, 0);
AppState.addEventListener?.('change', onAppState);
