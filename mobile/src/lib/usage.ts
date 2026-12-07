// Wellbeing: reports foreground minutes to POST /me/wellbeing/usage so daily limits, take-a-break and the 7-day
// chart work. Counts only while the app is active and signed in; sends every 5 minutes and when backgrounded.
// Only when the admin's `features.wellbeing` is exactly true (missing = off; lib/usageRule). Nothing is reported offline (minutes are just dropped).
import { AppState } from 'react-native';
import { call, useSession } from './api';
import { onLeave } from './accountScope';
import { useConfig } from './config';
import { usageStep } from './usageRule';

let since: number | null = null, pending = 0, started = false;
let lastModule = useSession.getState().module;   // minutes go to the app (Glow / Hush) they were spent in

async function flush() {
  if (since !== null) { pending += (Date.now() - since) / 60000; since = AppState.currentState === 'active' ? Date.now() : null; }
  const step = usageStep(pending, !!useSession.getState().token, useConfig.getState().cfg.features as any); pending = step.keep;
  const minutes = step.send; if (!minutes) return;
  try { await call('POST', '/me/wellbeing/usage', { minutes, module: lastModule === 'chat' ? 'hush' : 'glow' }); } catch { /* offline: drop, never block the UI */ }
}

export function startUsageReporter() {
  if (started) return; started = true;
  if (AppState.currentState === 'active') since = Date.now();
  AppState.addEventListener('change', s => {
    if (s === 'active') { if (since === null) since = Date.now(); }
    else { flush(); since = null; }
  });
  useSession.subscribe(st => { if (st.module !== lastModule) { flush().finally(() => { lastModule = st.module; }); } });
  setInterval(() => { if (AppState.currentState === 'active') flush(); }, 5 * 60 * 1000);
}
onLeave(() => { pending = 0; if (since !== null) since = Date.now(); });
