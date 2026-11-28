// Aggregate-only app telemetry (vibeloop3 #381, EM-22 Vibe Pulse). The server keeps daily totals only — no user id, no
// device id. Fire-and-forget: failures are ignored and never affect the app.
import { AppState, Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online, APP_VERSION, useSession } from './api';

const OPEN = 'vl.sessionOpen';   // set while the app is in the foreground; still set at next launch = last session crashed
let sent = false;

export function markCrashed() { AsyncStorage.setItem(OPEN, 'crash').catch(() => {}); }

/** Once per launch: report version/platform/module and whether the previous session ended without closing cleanly. */
export async function startTelemetry() {
  if (sent) return; sent = true;
  let prev: string | null = null; try { prev = await AsyncStorage.getItem(OPEN); } catch {}
  await AsyncStorage.setItem(OPEN, '1').catch(() => {});
  // a fatal JS error marks this session as crashed (native crashes leave the '1' marker behind, same result)
  try { const EU: any = (globalThis as any).ErrorUtils; const prevH = EU?.getGlobalHandler?.(); EU?.setGlobalHandler?.((e: any, fatal?: boolean) => { if (fatal) markCrashed(); prevH?.(e, fatal); }); } catch {}
  AppState.addEventListener('change', s => { AsyncStorage.setItem(OPEN, s === 'active' ? '1' : '0').catch(() => {}); });
  const send = () => { if (!online()) return false;
    call('POST', '/telemetry/session', { appVersion: APP_VERSION, platform: Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web',
      module: useSession.getState().module === 'chat' ? 'hush' : 'glow', previousSessionCrashed: prev === '1' || prev === 'crash' }).catch(() => {}); return true; };
  if (!send()) { const un = useSession.subscribe(s => { if (s.token && send()) un(); }); }
}

export const trackModuleSwitch = (to: 'social' | 'chat') => { if (online()) call('POST', '/telemetry/event', { kind: 'module_switch', to: to === 'chat' ? 'hush' : 'glow' }).catch(() => {}); };
export const trackPlayback = (startupMs: number, rebuffers: number) => { if (online() && startupMs >= 0) call('POST', '/telemetry/event', { kind: 'playback', startupMs: Math.round(startupMs), rebuffers }).catch(() => {}); };
