// Crash reporting (ENT-2): uncaught JS errors and unhandled promise rejections go to POST /client-errors on the
// signed-in server (scrubbed there; no auth needed, rate-limited per IP). Chains React Native's default handler so the
// red box / native crash behaviour is unchanged. Imported once from index.ts, before the app loads.
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession, APP_VERSION } from './api';

// CAT10K M092.A01 crash report consent: the person can turn crash reports off (Settings → Recovery & diagnostics).
export const CRASH_KEY = 'vibeloop.crashReports';
let crashOff = false;
require('./safeMode').initSafeMode();
AsyncStorage.getItem(CRASH_KEY).then(v => { crashOff = v === 'off'; }).catch(() => {});
export const setCrashReports = (on: boolean) => { crashOff = !on; AsyncStorage.setItem(CRASH_KEY, on ? 'on' : 'off').catch(() => {}); };
export const crashReportsOn = () => !crashOff;

let sending = 0;
export function report(e: unknown, fatal = false, route?: string) {
  if (sending > 5 || crashOff) return;                                      // never loop on a crash inside the reporter
  const err = e instanceof Error ? e : new Error(String(e));
  const { apiUrl } = useSession.getState(); if (!apiUrl) return;
  sending++;
  fetch(`${apiUrl}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ source: 'mobile', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route,
      appVersion: APP_VERSION, platform: `${Platform.OS} ${Platform.Version ?? ''}`.trim(), fatal }) })
    .catch(() => {}).finally(() => { sending--; });
}

const EU = (globalThis as any).ErrorUtils;
if (EU?.getGlobalHandler) {
  const prev = EU.getGlobalHandler();
  EU.setGlobalHandler((e: unknown, isFatal?: boolean) => { try { report(e, !!isFatal); if (isFatal) require('./safeMode').noteFatalCrash(); } catch {} prev?.(e, isFatal); });
}
const g = globalThis as any;
if (typeof g.addEventListener === 'function') {               // web build
  g.addEventListener('error', (ev: any) => report(ev?.error ?? ev?.message));
  g.addEventListener('unhandledrejection', (ev: any) => report(ev?.reason));
}
